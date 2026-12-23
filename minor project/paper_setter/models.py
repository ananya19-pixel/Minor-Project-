from django.contrib.auth.models import User
from django.db import models


class EducatorProfile(models.Model):
    """Academic profile linked to a registered faculty account."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    full_name = models.CharField(max_length=150)
    designation = models.CharField(max_length=120, default="Assistant Professor")
    institution = models.CharField(max_length=200, default="Greenfield Institute of Technology")
    department = models.CharField(max_length=150, default="Computer Science and Engineering")
    academic_term = models.CharField(max_length=60, default="Fall 2026")
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def initials(self):
        parts = [p for p in self.full_name.replace("Dr.", "").replace("Prof.", "").strip().split() if p]
        if not parts:
            return "EF"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()

    def __str__(self):
        return f"{self.full_name} ({self.institution})"


class Subject(models.Model):
    """Academic course / subject in the repository."""

    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=160)
    department = models.CharField(max_length=150, default="Computer Science and Engineering")
    description = models.TextField(blank=True, default="")
    units = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} {self.name}"


class Question(models.Model):
    """Verified or AI-assisted question stored in the institutional repository."""

    TYPE_MCQ = "MCQ"
    TYPE_SHORT = "Short Answer"
    TYPE_LONG = "Long Answer"
    TYPE_CASE = "Case-Based"
    QUESTION_TYPES = [
        (TYPE_MCQ, "MCQ"),
        (TYPE_SHORT, "Short Answer"),
        (TYPE_LONG, "Long Answer"),
        (TYPE_CASE, "Case-Based"),
    ]

    DIFF_EASY = "Easy"
    DIFF_MEDIUM = "Medium"
    DIFF_HARD = "Hard"
    DIFFICULTIES = [
        (DIFF_EASY, "Easy"),
        (DIFF_MEDIUM, "Medium"),
        (DIFF_HARD, "Hard"),
    ]

    BLOOM_REMEMBER = "Remember"
    BLOOM_UNDERSTAND = "Understand"
    BLOOM_APPLY = "Apply"
    BLOOM_ANALYZE = "Analyze"
    BLOOM_EVALUATE = "Evaluate"
    BLOOM_LEVELS = [
        (BLOOM_REMEMBER, "Remember"),
        (BLOOM_UNDERSTAND, "Understand"),
        (BLOOM_APPLY, "Apply"),
        (BLOOM_ANALYZE, "Analyze"),
        (BLOOM_EVALUATE, "Evaluate"),
    ]

    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="questions")
    topic = models.CharField(max_length=160, default="General")
    text = models.TextField()
    question_type = models.CharField(max_length=24, choices=QUESTION_TYPES, default=TYPE_SHORT)
    difficulty = models.CharField(max_length=16, choices=DIFFICULTIES, default=DIFF_MEDIUM)
    bloom_level = models.CharField(max_length=24, choices=BLOOM_LEVELS, default=BLOOM_UNDERSTAND)
    marks = models.PositiveIntegerField(default=5)
    options = models.JSONField(default=list, blank=True)
    correct_answer = models.TextField(blank=True, default="")
    marking_scheme = models.TextField(blank=True, default="")
    is_verified = models.BooleanField(default=True)
    is_ai_generated = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="questions"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["subject__code", "difficulty", "id"]

    def to_dict(self):
        return {
            "id": self.id,
            "subject_id": self.subject_id,
            "subject_code": self.subject.code,
            "subject_name": self.subject.name,
            "topic": self.topic,
            "text": self.text,
            "question_type": self.question_type,
            "difficulty": self.difficulty,
            "bloom_level": self.bloom_level,
            "marks": self.marks,
            "options": self.options or [],
            "correct_answer": self.correct_answer,
            "marking_scheme": self.marking_scheme,
            "is_verified": self.is_verified,
            "is_ai_generated": self.is_ai_generated,
        }

    def __str__(self):
        return f"[{self.subject.code}] {self.text[:60]}"


class Blueprint(models.Model):
    """Reusable examination structure blueprint."""

    title = models.CharField(max_length=180)
    subject = models.ForeignKey(Subject, on_delete=models.SET_NULL, null=True, blank=True)
    total_marks = models.PositiveIntegerField(default=50)
    duration_mins = models.PositiveIntegerField(default=90)
    passing_marks = models.PositiveIntegerField(default=20)
    negative_marking = models.BooleanField(default=False)
    sections_config = models.JSONField(default=list)
    difficulty_weights = models.JSONField(default=dict)
    bloom_weights = models.JSONField(default=dict)
    is_preset = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE, null=True, blank=True, related_name="blueprints"
    )
    trial_session_key = models.CharField(max_length=64, blank=True, default="", db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_preset", "-created_at"]

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "subject_id": self.subject_id,
            "subject_label": str(self.subject) if self.subject else "General",
            "total_marks": self.total_marks,
            "duration_mins": self.duration_mins,
            "passing_marks": self.passing_marks,
            "negative_marking": self.negative_marking,
            "sections_config": self.sections_config or [],
            "difficulty_weights": self.difficulty_weights or {"Easy": 30, "Medium": 50, "Hard": 20},
            "bloom_weights": self.bloom_weights or {},
            "is_preset": self.is_preset,
        }

    def __str__(self):
        return f"{self.title} ({self.total_marks}M)"


class ExamPaper(models.Model):
    """Generated examination paper with metadata, formatting, and audit state."""

    STATUS_DRAFT = "Draft"
    STATUS_FINALIZED = "Finalized"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_FINALIZED, "Finalized"),
    ]

    title = models.CharField(max_length=200, default="Untitled Examination Paper")
    subject = models.ForeignKey(Subject, on_delete=models.SET_NULL, null=True, blank=True)
    subject_code_custom = models.CharField(max_length=60, blank=True, default="")
    subject_name_custom = models.CharField(max_length=160, blank=True, default="")
    academic_term = models.CharField(max_length=80, default="Fall 2026")
    institution = models.CharField(max_length=200, default="Greenfield Institute of Technology")
    department = models.CharField(max_length=160, default="Department of Computer Science and Engineering")
    exam_date_shift = models.CharField(max_length=120, blank=True, default="")
    total_marks = models.PositiveIntegerField(default=0)
    duration_mins = models.PositiveIntegerField(default=0)
    passing_marks = models.PositiveIntegerField(default=0)
    negative_marking = models.BooleanField(default=False)
    sections_config = models.JSONField(default=list)
    difficulty_mix = models.JSONField(default=dict)
    bloom_mix = models.JSONField(default=dict)
    set_label = models.CharField(max_length=16, default="SET A")
    include_university_header = models.BooleanField(default=True)
    include_marking_scheme = models.BooleanField(default=False)
    shuffle_questions = models.BooleanField(default=False)
    general_instructions = models.JSONField(default=list)
    logo = models.ImageField(upload_to="logos/", null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE, null=True, blank=True, related_name="papers"
    )
    trial_session_key = models.CharField(max_length=64, blank=True, default="", db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def default_instructions(self):
        if self.general_instructions:
            return self.general_instructions
        items = [
            "Answer all sections. All questions are compulsory unless stated otherwise.",
            "Figures to the right indicate full marks.",
            "Draw neat, labeled diagrams wherever necessary to support your answers.",
        ]
        if self.negative_marking:
            items.append("Negative marking applies: 25% of question marks will be deducted for incorrect MCQ responses.")
        return items

    def __str__(self):
        return f"{self.title} ({self.status})"


class PaperQuestion(models.Model):
    """Ordered question entry inside an ExamPaper."""

    paper = models.ForeignKey(ExamPaper, on_delete=models.CASCADE, related_name="paper_questions")
    source_question = models.ForeignKey(
        Question, on_delete=models.SET_NULL, null=True, blank=True, related_name="usages"
    )
    section_index = models.PositiveIntegerField(default=0)
    section_name = models.CharField(max_length=120, default="Section A")
    order = models.PositiveIntegerField(default=1)
    topic = models.CharField(max_length=160, default="General")
    text = models.TextField()
    question_type = models.CharField(max_length=24, default="Short Answer")
    difficulty = models.CharField(max_length=16, default="Medium")
    bloom_level = models.CharField(max_length=24, default="Understand")
    marks = models.PositiveIntegerField(default=5)
    options = models.JSONField(default=list, blank=True)
    correct_answer = models.TextField(blank=True, default="")
    marking_scheme = models.TextField(blank=True, default="")
    is_compulsory = models.BooleanField(default=True)
    is_ai_generated = models.BooleanField(default=False)

    class Meta:
        ordering = ["section_index", "order", "id"]

    def to_dict(self):
        return {
            "id": self.id,
            "source_question_id": self.source_question_id,
            "section_index": self.section_index,
            "section_name": self.section_name,
            "order": self.order,
            "topic": self.topic,
            "text": self.text,
            "question_type": self.question_type,
            "difficulty": self.difficulty,
            "bloom_level": self.bloom_level,
            "marks": self.marks,
            "options": self.options or [],
            "correct_answer": self.correct_answer,
            "marking_scheme": self.marking_scheme,
            "is_compulsory": self.is_compulsory,
            "is_ai_generated": self.is_ai_generated,
        }

    def __str__(self):
        return f"Q{self.order} ({self.section_name}): {self.text[:50]}"


class SyllabusDocument(models.Model):
    """Uploaded syllabus/notes PDF, DOCX, TXT, pasted text, or URL for NLP ingestion."""

    paper = models.ForeignKey(
        ExamPaper, on_delete=models.CASCADE, null=True, blank=True, related_name="syllabus_docs"
    )
    subject = models.ForeignKey(Subject, on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=200)
    file = models.FileField(upload_to="syllabus/", null=True, blank=True)
    source_url = models.URLField(blank=True, default="")
    raw_text = models.TextField(blank=True, default="")
    extracted_topics = models.JSONField(default=list, blank=True)
    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE, null=True, blank=True, related_name="syllabus_docs"
    )
    trial_session_key = models.CharField(max_length=64, blank=True, default="", db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "source_url": self.source_url,
            "char_count": len(self.raw_text or ""),
            "extracted_topics": self.extracted_topics or [],
            "preview": (self.raw_text or "")[:260],
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M"),
        }

    def __str__(self):
        return self.title


class PaperFeedback(models.Model):
    """Post-download educator feedback."""

    paper = models.ForeignKey(ExamPaper, on_delete=models.CASCADE, related_name="feedbacks")
    rating = models.PositiveSmallIntegerField(default=5)
    comments = models.TextField(blank=True, default="")
    export_format = models.CharField(max_length=20, default="PDF")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Feedback {self.rating}/5 for {self.paper.title}"
