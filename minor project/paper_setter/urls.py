from django.urls import path
from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("dashboard/", views.index, name="dashboard"),
    path("blueprints/", views.index, name="blueprints"),
    path("wizard/", views.index, name="wizard"),
    path("question-bank/", views.index, name="question_bank"),
    path("preview/", views.index, name="preview"),
    path("profile/", views.index, name="profile"),

    # State & Auth APIs
    path("api/state/", views.api_state, name="api_state"),
    path("api/profile/", views.api_profile, name="api_profile"),
    path("api/trial/start/", views.api_trial_start, name="api_trial_start"),
    path("api/auth/register/", views.api_register, name="api_register"),
    path("api/auth/login/", views.api_login, name="api_login"),
    path("api/auth/logout/", views.api_logout, name="api_logout"),

    # Papers & Wizard APIs
    path("api/papers/", views.api_papers, name="api_papers"),
    path("api/papers/<int:paper_id>/", views.api_paper_detail, name="api_paper_detail"),
    path("api/papers/<int:paper_id>/duplicate/", views.api_paper_duplicate, name="api_paper_duplicate"),
    path("api/papers/<int:paper_id>/logo/", views.api_paper_upload_logo, name="api_paper_upload_logo"),
    path("api/papers/<int:paper_id>/syllabus/", views.api_paper_ingest_syllabus, name="api_paper_ingest_syllabus"),
    path("api/papers/<int:paper_id>/generate/", views.api_paper_generate, name="api_paper_generate"),
    path("api/papers/<int:paper_id>/questions/<int:pq_id>/", views.api_paper_question_detail, name="api_paper_question_detail"),
    path("api/papers/<int:paper_id>/questions/<int:pq_id>/replace/", views.api_paper_question_replace, name="api_paper_question_replace"),
    path("api/papers/<int:paper_id>/add-bank-question/", views.api_paper_add_bank_question, name="api_paper_add_bank_question"),
    path("api/papers/<int:paper_id>/shuffle/", views.api_paper_shuffle, name="api_paper_shuffle"),
    path("api/papers/<int:paper_id>/feedback/", views.api_paper_feedback, name="api_paper_feedback"),

    # Exports
    path("api/papers/<int:paper_id>/export/pdf/", views.export_paper_pdf, name="export_paper_pdf"),
    path("api/papers/<int:paper_id>/export/docx/", views.export_paper_docx, name="export_paper_docx"),

    # Question Bank & NLP Duplicate Check
    path("api/questions/", views.api_questions, name="api_questions"),
    path("api/questions/check-duplicate/", views.api_check_duplicate, name="api_check_duplicate"),

    # Blueprints
    path("api/blueprints/", views.api_blueprints, name="api_blueprints"),
    path("api/blueprints/<int:bp_id>/", views.api_blueprint_detail, name="api_blueprint_detail"),
]
