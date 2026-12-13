"""Computer vision engine using OpenCV YuNet (detection) and SFace (recognition)."""

from dataclasses import dataclass, field
import logging
from pathlib import Path
import cv2
import numpy as np

from config import (
    AMBIGUITY_MARGIN,
    DETECTION_NMS_THRESHOLD,
    DETECTION_SCORE_THRESHOLD,
    DETECTION_TOP_K,
    MIN_FACE_SIZE,
    RECOGNITION_THRESHOLD,
)
from student_loader import StudentData

logger = logging.getLogger(__name__)


@dataclass
class EnrolledStudent:
    """Stores a student's identity and extracted SFace embeddings in memory."""

    registration_number: str
    name: str
    embeddings: list[np.ndarray] = field(default_factory=list)


@dataclass
class FaceMatchResult:
    """Result of detecting and attempting to recognize a single face."""

    bbox: tuple[int, int, int, int]  # (x, y, w, h)
    is_recognized: bool
    registration_number: str | None = None
    name: str = "Unknown"
    similarity: float = 0.0
    is_ambiguous: bool = False


class FaceRecognitionEngine:
    """Wraps OpenCV FaceDetectorYN (YuNet) and FaceRecognizerSF (SFace)."""

    def __init__(
        self,
        yunet_model_path: Path,
        sface_model_path: Path,
        score_threshold: float = DETECTION_SCORE_THRESHOLD,
        nms_threshold: float = DETECTION_NMS_THRESHOLD,
        top_k: int = DETECTION_TOP_K,
        recognition_threshold: float = RECOGNITION_THRESHOLD,
        ambiguity_margin: float = AMBIGUITY_MARGIN,
        min_face_size: int = MIN_FACE_SIZE,
    ) -> None:
        if not yunet_model_path.exists():
            raise FileNotFoundError(
                f"YuNet model not found at '{yunet_model_path}'. "
                "Please download face_detection_yunet.onnx into the models/ directory."
            )
        if not sface_model_path.exists():
            raise FileNotFoundError(
                f"SFace model not found at '{sface_model_path}'. "
                "Please download face_recognition_sface.onnx into the models/ directory."
            )

        try:
            self.detector = cv2.FaceDetectorYN.create(
                str(yunet_model_path),
                "",
                (320, 320),
                score_threshold,
                nms_threshold,
                top_k,
            )
            self.recognizer = cv2.FaceRecognizerSF.create(
                str(sface_model_path),
                "",
            )
        except cv2.error as exc:
            raise RuntimeError(
                f"Failed to load ONNX models: {exc}. "
                "Verify that the model files are valid and compatible with OpenCV."
            ) from exc

        self.recognition_threshold = recognition_threshold
        self.ambiguity_margin = ambiguity_margin
        self.min_face_size = min_face_size
        self.enrolled_students: list[EnrolledStudent] = []

    def enroll_students(self, students: list[StudentData]) -> tuple[int, list[str]]:
        """Extract and store SFace embeddings for all valid student reference images.

        Returns:
            A tuple of (enrolled_student_count, warnings).
        """
        self.enrolled_students.clear()
        warnings: list[str] = []

        for student in students:
            embeddings: list[np.ndarray] = []
            for img_path, image in student.images:
                h, w = image.shape[:2]
                self.detector.setInputSize((w, h))
                _, faces = self.detector.detect(image)

                if faces is None or len(faces) == 0:
                    msg = f"No face detected in '{img_path}'. Skipping image."
                    logger.warning(msg)
                    warnings.append(msg)
                    continue

                if len(faces) > 1:
                    msg = (
                        f"Multiple faces ({len(faces)}) detected in '{img_path}'. "
                        "Reference photos must contain exactly one face. Skipping image."
                    )
                    logger.warning(msg)
                    warnings.append(msg)
                    continue

                face = faces[0]
                aligned = self.recognizer.alignCrop(image, face)
                embedding = self.recognizer.feature(aligned)
                if embedding is None or embedding.size == 0:
                    msg = f"Failed to extract facial embedding from '{img_path}'. Skipping."
                    logger.warning(msg)
                    warnings.append(msg)
                    continue

                embeddings.append(embedding.copy())

            if embeddings:
                self.enrolled_students.append(
                    EnrolledStudent(
                        registration_number=student.registration_number,
                        name=student.name,
                        embeddings=embeddings,
                    )
                )
            else:
                msg = (
                    f"Student '{student.registration_number}_{student.name}' has no valid "
                    "facial embeddings and was not enrolled."
                )
                logger.warning(msg)
                warnings.append(msg)

        return len(self.enrolled_students), warnings

    def match_embedding(self, query_embedding: np.ndarray) -> FaceMatchResult:
        """Compare a query embedding against all enrolled students."""
        if not self.enrolled_students:
            return FaceMatchResult(bbox=(0, 0, 0, 0), is_recognized=False)

        student_scores: list[tuple[float, EnrolledStudent]] = []
        for student in self.enrolled_students:
            best_for_student = max(
                float(
                    self.recognizer.match(
                        query_embedding, emb, cv2.FaceRecognizerSF_FR_COSINE
                    )
                )
                for emb in student.embeddings
            )
            student_scores.append((best_for_student, student))

        student_scores.sort(key=lambda item: item[0], reverse=True)
        best_score, best_student = student_scores[0]

        if best_score < self.recognition_threshold:
            return FaceMatchResult(
                bbox=(0, 0, 0, 0),
                is_recognized=False,
                similarity=best_score,
            )

        if len(student_scores) > 1:
            second_score = student_scores[1][0]
            if (best_score - second_score) < self.ambiguity_margin:
                return FaceMatchResult(
                    bbox=(0, 0, 0, 0),
                    is_recognized=False,
                    similarity=best_score,
                    is_ambiguous=True,
                )

        return FaceMatchResult(
            bbox=(0, 0, 0, 0),
            is_recognized=True,
            registration_number=best_student.registration_number,
            name=best_student.name,
            similarity=best_score,
        )

    def detect_and_recognize(self, frame: np.ndarray) -> list[FaceMatchResult]:
        """Detect all faces in a frame and attempt to recognize each one."""
        h, w = frame.shape[:2]
        self.detector.setInputSize((w, h))
        _, faces = self.detector.detect(frame)

        if faces is None or len(faces) == 0:
            return []

        results: list[FaceMatchResult] = []
        for face in faces:
            x, y, fw, fh = (int(face[0]), int(face[1]), int(face[2]), int(face[3]))
            if fw < self.min_face_size or fh < self.min_face_size:
                results.append(
                    FaceMatchResult(bbox=(x, y, fw, fh), is_recognized=False)
                )
                continue

            aligned = self.recognizer.alignCrop(frame, face)
            embedding = self.recognizer.feature(aligned)
            if embedding is None or embedding.size == 0:
                results.append(
                    FaceMatchResult(bbox=(x, y, fw, fh), is_recognized=False)
                )
                continue

            match = self.match_embedding(embedding)
            match.bbox = (x, y, fw, fh)
            results.append(match)

        return results
