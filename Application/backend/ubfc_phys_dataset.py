"""
UBFC-Phys Dataset Handler for Stress Classification

This module extracts facial emotion and action unit features from UBFC-Phys videos
and prepares training data for the stress classifier.

WARNING: These are task-condition-based stress labels derived from the experimental
tasks (rest, speech, arithmetic) and scenario (control vs. test). They are NOT clinical
stress/anxiety diagnoses. Use with caution and appropriate disclaimers.

Dataset structure:
  UBFC-Phys/
    s1/
      vid_s1_T1.avi
      vid_s1_T2.avi
      vid_s1_T3.avi
      info_s1.txt
    s2/
      ...

Label mapping:
  T1 (Rest) → Low stress
  T2/T3 (Speech/Arithmetic) + ctrl scenario → Medium stress
  T2/T3 (Speech/Arithmetic) + test scenario → High stress
"""

import os
import cv2
import re
import numpy as np
import pandas as pd
import logging
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from PIL import Image

# Import from existing stress analyzer
from app.services.stress_analyzer import (
    detect_faces,
    crop_primary_face,
    get_swin_fer_inference,
    get_opengraphau_detector,
    get_face_detector,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
FRAME_SAMPLE_RATE_SECONDS = 1.0  # Sample 1 frame per second
CLIP_LENGTH_SECONDS = 10  # Split videos into 10-second clips
MAX_FRAMES_PER_CLIP = 10  # Maximum frames to extract per clip
DEBUG_SAVE_CROPS = False  # Set to True to save debug face crops
DEBUG_CROPS_DIR = "debug_face_crops"

# Feature aggregation types
AGGREGATION_TYPES = ['mean', 'max', 'std']


class UBFCPhysDataset:
    """Handler for UBFC-Phys dataset feature extraction."""

    def __init__(self, dataset_root: str, output_csv: str = None):
        """
        Initialize UBFC-Phys dataset handler.

        Args:
            dataset_root: Root path to UBFC-Phys dataset
            output_csv: Path to save extracted features CSV
        """
        self.dataset_root = Path(dataset_root)
        self.output_csv = output_csv or "ubfc_phys_fer_au_features.csv"
        self.features_data = []
        self.skipped_videos = []
        self.valid_frame_counts = []

        # Initialize models (loaded once and reused)
        logger.info("Initializing models...")
        self.swin_fer = get_swin_fer_inference()
        self.au_detector = get_opengraphau_detector()
        self.face_detector = get_face_detector()
        logger.info("Models loaded successfully")

    def scan_dataset(self) -> List[Dict]:
        """
        Scan UBFC-Phys dataset structure and find all subjects and videos.

        Returns:
            List of dicts with subject info: {subject_id, video_path, task, scenario}
        """
        samples = []

        if not self.dataset_root.exists():
            raise ValueError(f"Dataset root not found: {self.dataset_root}")

        # Find all subject folders (s1, s2, s3, ...)
        subject_dirs = sorted([d for d in self.dataset_root.iterdir() if d.is_dir() and d.name.startswith('s')])
        logger.info(f"Found {len(subject_dirs)} subject folders")

        for subject_dir in subject_dirs:
            subject_id = subject_dir.name  # e.g., "s1"

            # Parse scenario from info file
            info_file = subject_dir / f"info_{subject_id}.txt"
            if not info_file.exists():
                logger.warning(f"Missing info file: {info_file}")
                scenario = "unknown"
            else:
                scenario = self._parse_scenario(info_file)
                if scenario == "unknown":
                    logger.warning(f"Could not parse scenario from {info_file}")

            # Find video files for this subject
            for task in ["T1", "T2", "T3"]:
                video_path = subject_dir / f"vid_{subject_id}_{task}.avi"

                if not video_path.exists():
                    logger.debug(f"Missing video: {video_path}")
                    continue

                samples.append({
                    'subject_id': subject_id,
                    'video_path': str(video_path),
                    'task': task,
                    'scenario': scenario,
                })

        logger.info(f"Found {len(samples)} video files across all subjects")
        return samples

    def _parse_scenario(self, info_file: Path) -> str:
        """
        Parse scenario (ctrl or test) from info file.

        Args:
            info_file: Path to info_sX.txt file

        Returns:
            'ctrl', 'test', or 'unknown'
        """
        try:
            with open(info_file, 'r') as f:
                content = f.read().lower()

            if 'test' in content:
                return 'test'
            elif 'ctrl' in content:
                return 'ctrl'
            else:
                return 'unknown'
        except Exception as e:
            logger.warning(f"Error reading {info_file}: {e}")
            return 'unknown'

    def _assign_label(self, task: str, scenario: str) -> Optional[str]:
        """
        Assign stress label based on task and scenario.

        Args:
            task: 'T1', 'T2', or 'T3'
            scenario: 'ctrl', 'test', or 'unknown'

        Returns:
            'Low', 'Medium', 'High', or None if cannot assign
        """
        if task == "T1":
            return "Low"  # Rest task
        elif task in ["T2", "T3"]:
            if scenario == "ctrl":
                return "Medium"  # Non-stressful condition
            elif scenario == "test":
                return "High"  # Stressful condition
            else:
                return None  # Unknown scenario, skip
        else:
            return None

    def extract_features_from_video(self, video_path: str, task: str, scenario: str, subject_id: str) -> List[Dict]:
        """
        Extract features from a video file by sampling frames and aggregating at clip level.

        Args:
            video_path: Path to video file
            task: Task identifier ('T1', 'T2', 'T3')
            scenario: Scenario ('ctrl', 'test', 'unknown')
            subject_id: Subject identifier

        Returns:
            List of clip-level feature dicts
        """
        label = self._assign_label(task, scenario)
        if label is None:
            logger.warning(f"Cannot assign label for {subject_id} {task} {scenario}, skipping")
            return []

        clip_data = []

        try:
            cap = cv2.VideoCapture(video_path)
            if not cap.isOpened():
                logger.error(f"Cannot open video: {video_path}")
                self.skipped_videos.append(video_path)
                return []

            fps = cap.get(cv2.CAP_PROP_FPS)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            duration_seconds = total_frames / fps

            logger.info(f"Processing {subject_id}/{task}: {duration_seconds:.1f}s, {total_frames} frames @ {fps} fps")

            # Calculate frame sampling interval
            frame_interval = max(1, int(fps * FRAME_SAMPLE_RATE_SECONDS))

            # Split video into clips
            clip_start_frame = 0
            while clip_start_frame < total_frames:
                clip_end_frame = min(clip_start_frame + int(fps * CLIP_LENGTH_SECONDS), total_frames)
                clip_start_sec = clip_start_frame / fps
                clip_end_sec = clip_end_frame / fps

                # Extract and aggregate features for this clip
                clip_features = self._extract_clip_features(
                    cap, clip_start_frame, clip_end_frame, frame_interval
                )

                if clip_features is not None:
                    clip_features['subject_id'] = subject_id
                    clip_features['video_path'] = video_path
                    clip_features['task'] = task
                    clip_features['scenario'] = scenario
                    clip_features['label'] = label
                    clip_features['clip_start_sec'] = clip_start_sec
                    clip_features['clip_end_sec'] = clip_end_sec

                    clip_data.append(clip_features)

                clip_start_frame = clip_end_frame

            cap.release()

        except Exception as e:
            logger.error(f"Error processing {video_path}: {e}")
            self.skipped_videos.append(video_path)

        return clip_data

    def _extract_clip_features(self, cap: cv2.VideoCapture, start_frame: int, end_frame: int,
                                frame_interval: int) -> Optional[Dict]:
        """
        Extract and aggregate features for a video clip.

        Args:
            cap: OpenCV video capture object
            start_frame: Starting frame number
            end_frame: Ending frame number
            frame_interval: Sample every N frames

        Returns:
            Dict with aggregated features or None if no valid frames
        """
        frame_features = []
        valid_frame_count = 0

        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

        for frame_idx in range(start_frame, end_frame, frame_interval):
            if len(frame_features) >= MAX_FRAMES_PER_CLIP:
                break

            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = cap.read()

            if not ret:
                break

            # Extract features from frame
            frame_feat = self._extract_frame_features(frame)

            if frame_feat is not None:
                frame_features.append(frame_feat)
                valid_frame_count += 1

        if not frame_features:
            logger.debug(f"No valid frames extracted for clip {start_frame}:{end_frame}")
            return None

        # Aggregate features
        aggregated = self._aggregate_frame_features(frame_features)
        aggregated['valid_frame_count'] = valid_frame_count

        self.valid_frame_counts.append(valid_frame_count)

        return aggregated

    def _extract_frame_features(self, frame: np.ndarray) -> Optional[Dict]:
        """
        Extract FER and AU features from a single frame.

        Args:
            frame: OpenCV frame (BGR)

        Returns:
            Dict with emotion and AU features or None if no face detected
        """
        try:
            # Detect faces
            faces = detect_faces(frame)

            if not faces:
                return None

            # Crop largest face
            face_crop = crop_primary_face(frame, faces)

            # Convert to RGB and PIL Image for models
            face_rgb = cv2.cvtColor(face_crop, cv2.COLOR_BGR2RGB)
            face_image = Image.fromarray(face_rgb)

            # Extract emotion features (FER)
            fer_result = self.swin_fer.predict(face_image)
            emotion_probs = np.array(fer_result['probabilities'])

            # Extract AU features
            au_result = self.au_detector.predict(face_image)
            au_probs = np.array(au_result['probabilities'])

            # Combine features
            combined_features = np.concatenate([emotion_probs, au_probs])

            # Save optional debug crop
            if DEBUG_SAVE_CROPS:
                os.makedirs(DEBUG_CROPS_DIR, exist_ok=True)
                debug_path = os.path.join(DEBUG_CROPS_DIR, f"crop_{len(self.features_data)}.jpg")
                cv2.imwrite(debug_path, face_crop)

            return {
                'features': combined_features,
                'emotion_probs': emotion_probs,
                'au_probs': au_probs,
            }

        except Exception as e:
            logger.debug(f"Error extracting features from frame: {e}")
            return None

    def _aggregate_frame_features(self, frame_features: List[Dict]) -> Dict:
        """
        Aggregate frame-level features to clip-level using mean, max, std.

        Args:
            frame_features: List of frame feature dicts

        Returns:
            Dict with aggregated features
        """
        features_array = np.array([f['features'] for f in frame_features])  # Shape: (num_frames, 48)

        aggregated = {}

        # Emotion feature names
        emotion_names = ['Angry', 'Disgust', 'Fear', 'Happy', 'Sad', 'Surprise', 'Neutral']

        # Aggregate emotion features (indices 0-6)
        for i, emotion_name in enumerate(emotion_names):
            values = features_array[:, i]
            aggregated[f'{emotion_name}_mean'] = float(np.mean(values))
            aggregated[f'{emotion_name}_max'] = float(np.max(values))
            aggregated[f'{emotion_name}_std'] = float(np.std(values))

        # Aggregate AU features (indices 7-47)
        for au_idx in range(1, 42):  # AU1 to AU41
            feature_idx = 6 + au_idx  # Offset by 7 emotion features
            values = features_array[:, feature_idx]
            aggregated[f'AU{au_idx:02d}_mean'] = float(np.mean(values))
            aggregated[f'AU{au_idx:02d}_max'] = float(np.max(values))
            aggregated[f'AU{au_idx:02d}_std'] = float(np.std(values))

        return aggregated

    def process_dataset(self) -> pd.DataFrame:
        """
        Process entire dataset and create feature CSV.

        Returns:
            DataFrame with all extracted features
        """
        logger.info("Starting dataset processing...")

        # Scan dataset
        samples = self.scan_dataset()
        logger.info(f"Processing {len(samples)} video samples")

        # Process each video
        for i, sample in enumerate(samples, 1):
            logger.info(f"[{i}/{len(samples)}] Processing {sample['subject_id']}/{sample['task']}")

            clip_data = self.extract_features_from_video(
                sample['video_path'],
                sample['task'],
                sample['scenario'],
                sample['subject_id']
            )

            self.features_data.extend(clip_data)
            logger.info(f"  → Created {len(clip_data)} clips")

        # Create DataFrame
        if not self.features_data:
            logger.warning("No features extracted!")
            return pd.DataFrame()

        df = pd.DataFrame(self.features_data)

        logger.info(f"Total clips created: {len(df)}")
        logger.info(f"Total skipped videos: {len(self.skipped_videos)}")
        if self.valid_frame_counts:
            logger.info(f"Average frames per clip: {np.mean(self.valid_frame_counts):.1f}")
            logger.info(f"Label distribution:\n{df['label'].value_counts()}")

        return df

    def save_features(self, df: pd.DataFrame, append: bool = False):
        """Save features to CSV."""
        output_path = Path(self.output_csv)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if append and output_path.exists():
            logger.info(f"Existing CSV found at {output_path}. Appending new features.")
            existing_df = pd.read_csv(output_path)
            combined_df = pd.concat([existing_df, df], ignore_index=True)
            before = len(combined_df)
            combined_df = combined_df.drop_duplicates(
                subset=['subject_id', 'video_path', 'task', 'scenario', 'clip_start_sec', 'clip_end_sec'],
                keep='last'
            )
            dropped = before - len(combined_df)
            if dropped > 0:
                logger.info(f"Removed {dropped} duplicate rows based on clip metadata.")
            combined_df.to_csv(output_path, index=False)
            saved_df = combined_df
        else:
            df.to_csv(output_path, index=False)
            saved_df = df

        logger.info(f"Features saved to {output_path}")

        # Print sample
        logger.info(f"\nDataFrame shape: {saved_df.shape}")
        logger.info(f"Columns: {list(saved_df.columns)[:10]}... (showing first 10)")
        if len(saved_df) > 0:
            logger.info(f"\nFirst row metadata:\n{saved_df[['subject_id', 'task', 'scenario', 'label', 'valid_frame_count']].iloc[0]}")


def build_ubfc_features(dataset_root: str, output_csv: str = None, append: bool = False):
    """
    Build feature CSV from UBFC-Phys dataset.

    Args:
        dataset_root: Path to UBFC-Phys root directory
        output_csv: Output CSV path
        append: Whether to append to an existing CSV instead of overwriting
    """
    handler = UBFCPhysDataset(dataset_root, output_csv)
    df = handler.process_dataset()
    handler.save_features(df, append=append)
    return df


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Extract features from UBFC-Phys dataset")
    parser.add_argument("--dataset_root", type=str, required=True, help="Root path to UBFC-Phys dataset")
    parser.add_argument("--output_csv", type=str, default="ubfc_phys_fer_au_features.csv",
                       help="Output CSV file path")
    parser.add_argument("--append", action="store_true",
                       help="Append extracted features to the existing CSV instead of overwriting")
    parser.add_argument("--sample_rate", type=float, default=FRAME_SAMPLE_RATE_SECONDS,
                       help="Frame sampling rate in seconds")
    parser.add_argument("--clip_length", type=float, default=CLIP_LENGTH_SECONDS,
                       help="Clip length in seconds")

    args = parser.parse_args()

    # Update configuration
    FRAME_SAMPLE_RATE_SECONDS = args.sample_rate
    CLIP_LENGTH_SECONDS = args.clip_length

    build_ubfc_features(args.dataset_root, args.output_csv, append=args.append)
