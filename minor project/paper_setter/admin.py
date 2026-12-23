from django.contrib import admin
from .models import (
    Blueprint,
    EducatorProfile,
    ExamPaper,
    PaperFeedback,
    PaperQuestion,
    Question,
    Subject,
    SyllabusDocument,
)


@admin.register(EducatorProfile)
class EducatorProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "designation", "institution", "department", "academic_term")


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "department")
    search_fields = ("code", "name")


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("subject", "topic", "question_type", "difficulty", "bloom_level", "marks", "is_verified")
    list_filter = ("subject", "question_type", "difficulty", "bloom_level", "is_verified")
    search_fields = ("text", "topic")


@admin.register(Blueprint)
class BlueprintAdmin(admin.ModelAdmin):
    list_display = ("title", "subject", "total_marks", "duration_mins", "is_preset")


@admin.register(ExamPaper)
class ExamPaperAdmin(admin.ModelAdmin):
    list_display = ("title", "subject", "total_marks", "status", "set_label", "updated_at")
    list_filter = ("status", "set_label")


@admin.register(PaperQuestion)
class PaperQuestionAdmin(admin.ModelAdmin):
    list_display = ("paper", "section_name", "order", "question_type", "difficulty", "marks")


@admin.register(SyllabusDocument)
class SyllabusDocumentAdmin(admin.ModelAdmin):
    list_display = ("title", "subject", "created_at")


@admin.register(PaperFeedback)
class PaperFeedbackAdmin(admin.ModelAdmin):
    list_display = ("paper", "rating", "export_format", "created_at")
