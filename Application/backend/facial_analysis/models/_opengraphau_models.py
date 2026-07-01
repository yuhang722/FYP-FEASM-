from __future__ import annotations

import math

import numpy as np
import torch
from torch import Tensor, nn
import torch.nn.functional as F
from torch.autograd import Variable

from ._opengraphau_basic_block import LinearBlock, bn_init
from ._opengraphau_graph import create_e_matrix, normalize_digraph
from ._opengraphau_graph_edge_model import GEM
from ._opengraphau_swin_transformer import (
    swin_transformer_base,
    swin_transformer_small,
    swin_transformer_tiny,
)


VALID_SWIN_BACKBONES = (
    "swin_transformer_tiny",
    "swin_transformer_small",
    "swin_transformer_base",
)


def build_backbone(backbone: str) -> nn.Module:
    if backbone == "swin_transformer_tiny":
        return swin_transformer_tiny(pretrained=False)
    if backbone == "swin_transformer_small":
        return swin_transformer_small(pretrained=False)
    if backbone == "swin_transformer_base":
        return swin_transformer_base(pretrained=False)
    raise ValueError(
        f"Unsupported OpenGraphAU backbone '{backbone}'. "
        f"Expected one of {VALID_SWIN_BACKBONES}."
    )


class Stage1GNN(nn.Module):
    def __init__(self, in_channels: int, num_classes: int, neighbor_num: int = 4, metric: str = "dots") -> None:
        super().__init__()
        self.in_channels = in_channels
        self.num_classes = num_classes
        self.relu = nn.ReLU()
        self.metric = metric
        self.neighbor_num = neighbor_num

        self.U = nn.Linear(self.in_channels, self.in_channels)
        self.V = nn.Linear(self.in_channels, self.in_channels)
        self.bnv = nn.BatchNorm1d(num_classes)

        self.U.weight.data.normal_(0, math.sqrt(2.0 / self.in_channels))
        self.V.weight.data.normal_(0, math.sqrt(2.0 / self.in_channels))
        self.bnv.weight.data.fill_(1)
        self.bnv.bias.data.zero_()

    def forward(self, x: Tensor) -> Tensor:
        batch_size, num_nodes, channels = x.shape

        if self.metric == "dots":
            similarity = x.detach()
            similarity = torch.einsum("b i j , b j k -> b i k", similarity, similarity.transpose(1, 2))
            threshold = similarity.topk(k=self.neighbor_num, dim=-1, largest=True)[0][:, :, -1].view(batch_size, num_nodes, 1)
            adjacency = (similarity >= threshold).float()
        elif self.metric == "cosine":
            similarity = F.normalize(x.detach(), p=2, dim=-1)
            similarity = torch.einsum("b i j , b j k -> b i k", similarity, similarity.transpose(1, 2))
            threshold = similarity.topk(k=self.neighbor_num, dim=-1, largest=True)[0][:, :, -1].view(batch_size, num_nodes, 1)
            adjacency = (similarity >= threshold).float()
        elif self.metric == "l1":
            similarity = x.detach().repeat(1, num_nodes, 1).view(batch_size, num_nodes, num_nodes, channels)
            similarity = torch.pow(similarity.transpose(1, 2) - similarity, 2)
            similarity = torch.sqrt(similarity.sum(dim=-1))
            threshold = similarity.topk(k=self.neighbor_num, dim=-1, largest=False)[0][:, :, -1].view(batch_size, num_nodes, 1)
            adjacency = (similarity <= threshold).float()
        elif self.metric == "l2":
            similarity = x.detach().repeat(1, num_nodes, 1).view(batch_size, num_nodes, num_nodes, channels)
            similarity = torch.abs(similarity.transpose(1, 2) - similarity)
            similarity = similarity.sum(dim=-1)
            threshold = similarity.topk(k=self.neighbor_num, dim=-1, largest=False)[0][:, :, -1].view(batch_size, num_nodes, 1)
            adjacency = (similarity <= threshold).float()
        else:
            raise ValueError(f"Unsupported OpenGraphAU graph metric '{self.metric}'.")

        adjacency = normalize_digraph(adjacency)
        aggregate = torch.einsum("b i j, b j k -> b i k", adjacency, self.V(x))
        return self.relu(x + self.bnv(aggregate + self.U(x)))


class Stage1Head(nn.Module):
    def __init__(
        self,
        in_channels: int,
        num_main_classes: int = 27,
        num_sub_classes: int = 14,
        neighbor_num: int = 4,
        metric: str = "dots",
    ) -> None:
        super().__init__()
        self.num_main_classes = num_main_classes
        self.num_sub_classes = num_sub_classes
        self.main_class_linears = nn.ModuleList(
            [LinearBlock(in_channels, in_channels) for _ in range(self.num_main_classes)]
        )
        self.gnn = Stage1GNN(in_channels, self.num_main_classes, neighbor_num=neighbor_num, metric=metric)
        self.main_sc = nn.Parameter(torch.zeros(self.num_main_classes, in_channels))
        self.sub_sc = nn.Parameter(torch.zeros(self.num_sub_classes, in_channels))
        self.sub_list = [0, 1, 2, 4, 7, 8, 11]
        self.relu = nn.ReLU()

        nn.init.xavier_uniform_(self.main_sc)
        nn.init.xavier_uniform_(self.sub_sc)

    def forward(self, x: Tensor) -> Tensor:
        feature_maps = [layer(x).unsqueeze(1) for layer in self.main_class_linears]
        feature_maps = torch.cat(feature_maps, dim=1)
        graph_nodes = feature_maps.mean(dim=-2)
        graph_nodes = self.gnn(graph_nodes)
        _, num_nodes, channels = graph_nodes.shape

        main_sc = F.normalize(self.relu(self.main_sc), p=2, dim=-1)
        main_logits = F.normalize(graph_nodes, p=2, dim=-1)
        main_logits = (main_logits * main_sc.view(1, num_nodes, channels)).sum(dim=-1)

        sub_logits = []
        for index, main_au_index in enumerate(self.sub_list):
            left_index = 2 * index
            right_index = left_index + 1
            main_au = F.normalize(graph_nodes[:, main_au_index], p=2, dim=-1)

            left_sc = F.normalize(self.relu(self.sub_sc[left_index]), p=2, dim=-1)
            right_sc = F.normalize(self.relu(self.sub_sc[right_index]), p=2, dim=-1)

            sub_logits.append((main_au * left_sc.view(1, channels)).sum(dim=-1)[:, None])
            sub_logits.append((main_au * right_sc.view(1, channels)).sum(dim=-1)[:, None])

        return torch.cat([main_logits, torch.cat(sub_logits, dim=-1)], dim=-1)


class OpenGraphAUStage1(nn.Module):
    def __init__(
        self,
        num_main_classes: int = 27,
        num_sub_classes: int = 14,
        backbone: str = "swin_transformer_tiny",
        neighbor_num: int = 4,
        metric: str = "dots",
    ) -> None:
        super().__init__()
        self.backbone = build_backbone(backbone)
        self.in_channels = self.backbone.num_features
        self.out_channels = self.in_channels // 2
        self.backbone.head = None
        self.global_linear = LinearBlock(self.in_channels, self.out_channels)
        self.head = Stage1Head(self.out_channels, num_main_classes, num_sub_classes, neighbor_num, metric)

    def forward(self, x: Tensor) -> Tensor:
        x = self.backbone(x)
        x = self.global_linear(x)
        return self.head(x)


class Stage2GNNLayer(nn.Module):
    def __init__(self, in_channels: int, num_classes: int, dropout_rate: float = 0.1) -> None:
        super().__init__()
        self.in_channels = in_channels
        self.num_classes = num_classes
        self.U = nn.Linear(in_channels, in_channels, bias=False)
        self.V = nn.Linear(in_channels, in_channels, bias=False)
        self.A = nn.Linear(in_channels, in_channels, bias=False)
        self.B = nn.Linear(in_channels, in_channels, bias=False)
        self.E = nn.Linear(in_channels, in_channels, bias=False)
        self.dropout = nn.Dropout(dropout_rate)
        self.sigmoid = nn.Sigmoid()
        self.softmax = nn.Softmax(2)
        self.bnv = nn.BatchNorm1d(num_classes)
        self.bne = nn.BatchNorm1d(num_classes * num_classes)
        self.act = nn.ReLU()
        self._init_weights_linear(in_channels, 1)

    def _init_weights_linear(self, dim_in: int, gain: int) -> None:
        scale = gain * np.sqrt(2.0 / dim_in)
        self.U.weight.data.normal_(0, scale)
        self.V.weight.data.normal_(0, scale)
        self.A.weight.data.normal_(0, scale)
        self.B.weight.data.normal_(0, scale)
        self.E.weight.data.normal_(0, scale)
        bn_init(self.bnv)
        bn_init(self.bne)

    def forward(self, x: Tensor, edge: Tensor, start: Tensor, end: Tensor) -> tuple[Tensor, Tensor]:
        residual = x
        vix = self.A(x)
        vjx = self.B(x)
        edge_features = self.E(edge)

        edge = edge + self.act(
            self.bne(
                torch.einsum("ev, bvc -> bec", (end, vix))
                + torch.einsum("ev, bvc -> bec", (start, vjx))
                + edge_features
            )
        )

        edge_weights = self.sigmoid(edge)
        batch_size, _, channels = edge_weights.shape
        edge_weights = edge_weights.view(batch_size, self.num_classes, self.num_classes, channels)
        edge_weights = self.softmax(edge_weights)
        edge_weights = edge_weights.view(batch_size, -1, channels)

        uvx = self.V(x)
        uvx = torch.einsum("ev, bvc -> bec", (start, uvx))
        uix = self.U(x)
        x = uix + torch.einsum("ve, bec -> bvc", (end.t(), edge_weights * uvx)) / self.num_classes
        x = residual + self.act(self.bnv(x))
        return x, edge


class Stage2GNN(nn.Module):
    def __init__(self, in_channels: int, num_classes: int, layer_num: int = 2) -> None:
        super().__init__()
        start, end = create_e_matrix(num_classes)
        self.start = Variable(start, requires_grad=False)
        self.end = Variable(end, requires_grad=False)
        self.graph_layers = nn.ModuleList(
            [Stage2GNNLayer(in_channels, num_classes) for _ in range(layer_num)]
        )

    def forward(self, x: Tensor, edge: Tensor) -> tuple[Tensor, Tensor]:
        if x.is_cuda:
            self.start = self.start.to(x.device)
            self.end = self.end.to(x.device)
        for layer in self.graph_layers:
            x, edge = layer(x, edge, self.start, self.end)
        return x, edge


class Stage2Head(nn.Module):
    def __init__(self, in_channels: int, num_main_classes: int = 27, num_sub_classes: int = 14) -> None:
        super().__init__()
        self.num_main_classes = num_main_classes
        self.num_sub_classes = num_sub_classes
        self.main_class_linears = nn.ModuleList(
            [LinearBlock(in_channels, in_channels) for _ in range(self.num_main_classes)]
        )
        self.edge_extractor = GEM(in_channels, num_main_classes)
        self.gnn = Stage2GNN(in_channels, num_main_classes, 2)
        self.main_sc = nn.Parameter(torch.zeros(self.num_main_classes, in_channels))
        self.sub_sc = nn.Parameter(torch.zeros(self.num_sub_classes, in_channels))
        self.sub_list = [0, 1, 2, 4, 7, 8, 11]
        self.relu = nn.ReLU()

        nn.init.xavier_uniform_(self.main_sc)
        nn.init.xavier_uniform_(self.sub_sc)

    def forward(self, x: Tensor) -> Tensor:
        feature_maps = [layer(x).unsqueeze(1) for layer in self.main_class_linears]
        feature_maps = torch.cat(feature_maps, dim=1)
        graph_nodes = feature_maps.mean(dim=-2)
        graph_edges = self.edge_extractor(feature_maps, x).mean(dim=-2)
        graph_nodes, _ = self.gnn(graph_nodes, graph_edges)
        _, num_nodes, channels = graph_nodes.shape

        main_sc = F.normalize(self.relu(self.main_sc), p=2, dim=-1)
        main_logits = F.normalize(graph_nodes, p=2, dim=-1)
        main_logits = (main_logits * main_sc.view(1, num_nodes, channels)).sum(dim=-1)

        sub_logits = []
        for index, main_au_index in enumerate(self.sub_list):
            left_index = 2 * index
            right_index = left_index + 1
            main_au = F.normalize(graph_nodes[:, main_au_index], p=2, dim=-1)

            left_sc = F.normalize(self.relu(self.sub_sc[left_index]), p=2, dim=-1)
            right_sc = F.normalize(self.relu(self.sub_sc[right_index]), p=2, dim=-1)

            sub_logits.append((main_au * left_sc.view(1, channels)).sum(dim=-1)[:, None])
            sub_logits.append((main_au * right_sc.view(1, channels)).sum(dim=-1)[:, None])

        return torch.cat([main_logits, torch.cat(sub_logits, dim=-1)], dim=-1)


class OpenGraphAUStage2(nn.Module):
    def __init__(
        self,
        num_main_classes: int = 27,
        num_sub_classes: int = 14,
        backbone: str = "swin_transformer_tiny",
    ) -> None:
        super().__init__()
        self.backbone = build_backbone(backbone)
        self.in_channels = self.backbone.num_features
        self.out_channels = self.in_channels // 2
        self.backbone.head = None
        self.global_linear = LinearBlock(self.in_channels, self.out_channels)
        self.head = Stage2Head(self.out_channels, num_main_classes, num_sub_classes)

    def forward(self, x: Tensor) -> Tensor:
        x = self.backbone(x)
        x = self.global_linear(x)
        return self.head(x)
