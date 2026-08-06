"""Deterministic filtering and intent classification policies."""

from __future__ import annotations

import re

from services.rag_service.domain.models import AudienceComment, ClassifiedComment, Intent

_INTENT_PATTERNS: dict[Intent, tuple[str, ...]] = {
    Intent.PRICE: (r"học phí", r"bao nhiêu", r"\bgiá\b", r"\d+k\b", r"\bprice\b"),
    Intent.COURSE: (r"khóa học", r"lộ trình", r"nội dung học", r"học gì", r"giáo trình"),
    Intent.LEVEL: (r"người mới", r"mất gốc", r"chưa biết", r"đầu vào", r"xếp lớp"),
    Intent.SCHEDULE: (
        r"lịch học",
        r"khai giảng",
        r"buổi tối",
        r"cuối tuần",
        r"mấy buổi",
        r"thời lượng",
    ),
    Intent.FORMAT: (r"online", r"offline", r"trực tuyến", r"trực tiếp", r"học ở đâu"),
    Intent.TEACHER: (r"giáo viên", r"giảng viên", r"người hàn", r"kinh nghiệm"),
    Intent.TOPIK: (r"topik", r"chứng chỉ", r"đầu ra", r"du học", r"xin việc"),
    Intent.PROMOTION: (r"khuyến mãi", r"ưu đãi", r"\bdeal\b", r"giảm", r"quà tặng"),
    Intent.ORDER: (
        r"đăng ký",
        r"ghi danh",
        r"tư vấn",
        r"học thử",
        r"muốn học",
        r"học tiếng hàn",
        r"\bregister\b",
    ),
    Intent.POLICY: (r"học bù", r"bảo lưu", r"hoàn học phí", r"chuyển lớp", r"chữa bài", r"hỗ trợ"),
}

_PRIORITY: dict[Intent, float] = {
    Intent.ORDER: 1.0,
    Intent.PRICE: 0.95,
    Intent.PROMOTION: 0.9,
    Intent.TOPIK: 0.9,
    Intent.SCHEDULE: 0.85,
    Intent.LEVEL: 0.85,
    Intent.FORMAT: 0.8,
    Intent.POLICY: 0.8,
    Intent.TEACHER: 0.75,
    Intent.COURSE: 0.7,
    Intent.GENERAL: 0.4,
    Intent.NOISE: 0.0,
}


def _is_noise(text: str) -> bool:
    """Reject empty, emoji-only, and very short engagement comments."""

    normalized = re.sub(r"\s+", " ", text).strip()
    if not normalized:
        return True
    if normalized.lower() in {"hi", "hello", "ok", "haha", "wow", "up"}:
        return True
    return not any(character.isalnum() for character in normalized)


def classify_comment(comment: AudienceComment) -> ClassifiedComment:
    """Classify one Korean-course comment without calling an LLM."""

    text = re.sub(r"\s+", " ", comment.text).strip()
    if _is_noise(text):
        return ClassifiedComment(text, Intent.NOISE, 0.0, comment.timestamp)

    normalized = text.lower()
    matches = [
        intent
        for intent, patterns in _INTENT_PATTERNS.items()
        if any(re.search(pattern, normalized, flags=re.IGNORECASE) for pattern in patterns)
    ]
    intent = max(matches, key=_PRIORITY.get) if matches else Intent.GENERAL
    return ClassifiedComment(text, intent, _PRIORITY[intent], comment.timestamp)


def classify_actionable_comments(comments: list[AudienceComment]) -> list[ClassifiedComment]:
    """Classify comments and remove entries that contain no actionable signal."""

    classified = [classify_comment(comment) for comment in comments]
    return [comment for comment in classified if comment.intent is not Intent.NOISE]
