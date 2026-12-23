import json
import random

from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.models import User
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods

from .ai_engine import (
    audit_paper,
    extract_text_from_upload,
    extract_topics_from_text,
    find_semantic_duplicates,
    generate_contextual_question,
    recommend_paper_questions,
)
from .exporters import generate_paper_docx, generate_paper_pdf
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

TRIAL_PAPER_LIMIT = 2


def _ensure_session_key(request):
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def _owner_filter(request):
    """Scope papers/blueprints strictly to the authenticated user or trial session."""
    if request.user.is_authenticated:
        return Q(created_by=request.user)
    skey = request.session.session_key
    if not skey:
        return Q(pk__in=[])
    return Q(created_by__isnull=True, trial_session_key=skey)


def _accessible_questions_filter(request):
    """Return verified bank questions plus any user-authored questions."""
    if request.user.is_authenticated:
        return Q(is_verified=True) | Q(created_by=request.user)
    return Q(is_verified=True)


def _get_accessible_paper(request, paper_id):
    return get_object_or_404(ExamPaper.objects.filter(_owner_filter(request)), pk=paper_id)


def _serialize_paper(paper, include_details=True):
    questions = list(paper.paper_questions.all())
    audit = audit_paper(questions)
    data = {
        "id": paper.id,
        "title": paper.title,
        "subject_id": paper.subject_id,
        "subject_code": paper.subject.code if paper.subject else paper.subject_code_custom,
        "subject_name": paper.subject.name if paper.subject else paper.subject_name_custom,
        "subject_name_custom": paper.subject_name_custom,
        "academic_term": paper.academic_term,
        "institution": paper.institution,
        "department": paper.department,
        "exam_date_shift": paper.exam_date_shift,
        "total_marks": paper.total_marks,
        "duration_mins": paper.duration_mins,
        "passing_marks": paper.passing_marks,
        "negative_marking": paper.negative_marking,
        "sections_config": paper.sections_config or [],
        "difficulty_mix": paper.difficulty_mix or {"Easy": 30, "Medium": 50, "Hard": 20},
        "bloom_mix": paper.bloom_mix
        or {"Remember": 15, "Understand": 25, "Apply": 30, "Analyze": 20, "Evaluate": 10},
        "set_label": paper.set_label,
        "include_university_header": paper.include_university_header,
        "include_marking_scheme": paper.include_marking_scheme,
        "shuffle_questions": paper.shuffle_questions,
        "general_instructions": paper.default_instructions(),
        "logo_url": paper.logo.url if paper.logo else "",
        "status": paper.status,
        "question_count": len(questions),
        "assigned_marks": audit["total_marks"],
        "updated_at": paper.updated_at.strftime("%b %d, %Y %H:%M"),
        "audit": audit,
    }
    if include_details:
        data["questions"] = [q.to_dict() for q in questions]
        data["syllabus_docs"] = [d.to_dict() for d in paper.syllabus_docs.all()]
    return data


def _json_body(request):
    if not request.body:
        return {}
    try:
        return json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return {}


@ensure_csrf_cookie
def index(request, *args, **kwargs):
    """Serve the ExamForge single-page interface at root and SPA fallback routes."""
    return render(request, "paper_setter/index.html")


@require_http_methods(["GET"])
def api_state(request):
    """Return full workspace state for authenticated or trial users."""
    user = request.user
    trial_active = bool(request.session.get("trial_mode", False)) and not user.is_authenticated

    profile_data = None
    if user.is_authenticated:
        prof, _ = EducatorProfile.objects.get_or_create(
            user=user,
            defaults={
                "full_name": user.get_full_name() or user.username,
                "designation": "Faculty Member",
                "institution": "Greenfield Institute of Technology",
                "department": "Computer Science and Engineering",
                "academic_term": "Fall 2026",
            },
        )
        profile_data = {
            "full_name": prof.full_name,
            "designation": prof.designation,
            "institution": prof.institution,
            "department": prof.department,
            "academic_term": prof.academic_term,
            "email": user.email,
            "initials": prof.initials,
        }
    elif trial_active:
        profile_data = {
            "full_name": "Dr. Elena Vance",
            "designation": "Associate Professor (Free Trial)",
            "institution": "Greenfield Institute of Technology",
            "department": "Computer Science and Engineering",
            "academic_term": "Fall 2026",
            "email": "trial@examforge.edu",
            "initials": "EV",
        }

    papers_qs = ExamPaper.objects.filter(_owner_filter(request))
    papers = [_serialize_paper(p, include_details=False) for p in papers_qs]

    blueprints = []
    if user.is_authenticated:
        blueprints_qs = Blueprint.objects.filter(Q(is_preset=True) | _owner_filter(request))
        blueprints = [b.to_dict() for b in blueprints_qs]

    subjects = [
        {"id": s.id, "code": s.code, "name": s.name, "department": s.department, "units": s.units}
        for s in Subject.objects.all()
    ]
    bank_count = Question.objects.filter(_accessible_questions_filter(request)).count()

    return JsonResponse({
        "authenticated": user.is_authenticated,
        "trial_active": trial_active,
        "trial_papers_used": len(papers) if trial_active else 0,
        "trial_limit": TRIAL_PAPER_LIMIT,
        "profile": profile_data,
        "subjects": subjects,
        "papers": papers,
        "blueprints": blueprints,
        "question_bank_count": bank_count,
    })


@require_http_methods(["POST"])
def api_trial_start(request):
    _ensure_session_key(request)
    request.session["trial_mode"] = True
    request.session.modified = True
    return JsonResponse({"ok": True})


@require_http_methods(["POST"])
def api_register(request):
    data = _json_body(request)
    full_name = (data.get("full_name") or "").strip()
    institution = (data.get("institution") or "Greenfield Institute of Technology").strip()
    department = (data.get("department") or "Computer Science and Engineering").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not full_name or not email or len(password) < 6:
        return JsonResponse(
            {"error": "Please provide your full name, valid institutional email, and a password (min 6 chars)."},
            status=400,
        )
    if User.objects.filter(Q(username=email) | Q(email=email)).exists():
        return JsonResponse({"error": "An account with this institutional email already exists."}, status=400)

    user = User.objects.create_user(username=email, email=email, password=password)
    EducatorProfile.objects.create(
        user=user,
        full_name=full_name,
        designation="Professor",
        institution=institution,
        department=department,
        academic_term="Fall 2026",
    )

    # Carry over any trial papers created in this browser session
    old_skey = request.session.session_key
    if old_skey:
        ExamPaper.objects.filter(created_by__isnull=True, trial_session_key=old_skey).update(
            created_by=user, trial_session_key=""
        )
        Blueprint.objects.filter(created_by__isnull=True, trial_session_key=old_skey).update(
            created_by=user, trial_session_key=""
        )
        SyllabusDocument.objects.filter(created_by__isnull=True, trial_session_key=old_skey).update(
            created_by=user, trial_session_key=""
        )

    login(request, user)
    request.session["trial_mode"] = False
    return JsonResponse({"ok": True})


@require_http_methods(["POST"])
def api_login(request):
    data = _json_body(request)
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    user = authenticate(request, username=email, password=password)
    if user is None:
        return JsonResponse({"error": "Invalid institutional email or password."}, status=401)
    login(request, user)
    request.session["trial_mode"] = False
    return JsonResponse({"ok": True})


@require_http_methods(["POST"])
def api_logout(request):
    logout(request)
    request.session["trial_mode"] = False
    return JsonResponse({"ok": True})


@require_http_methods(["GET", "PATCH"])
def api_profile(request):
    """View and update registered faculty profile & password."""
    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Profile is available only for registered faculty accounts."},
            status=403,
        )
    user = request.user
    prof, _ = EducatorProfile.objects.get_or_create(
        user=user,
        defaults={
            "full_name": user.get_full_name() or user.username,
            "designation": "Professor",
            "institution": "Greenfield Institute of Technology",
            "department": "Computer Science and Engineering",
            "academic_term": "Fall 2026",
        },
    )
    if request.method == "PATCH":
        data = _json_body(request)
        if "full_name" in data and data["full_name"].strip():
            prof.full_name = data["full_name"].strip()
        if "designation" in data and data["designation"].strip():
            prof.designation = data["designation"].strip()
        if "institution" in data and data["institution"].strip():
            prof.institution = data["institution"].strip()
        if "department" in data and data["department"].strip():
            prof.department = data["department"].strip()
        if "academic_term" in data and data["academic_term"].strip():
            prof.academic_term = data["academic_term"].strip()
        if "email" in data and data["email"].strip():
            new_email = data["email"].strip().lower()
            if User.objects.filter(Q(username=new_email) | Q(email=new_email)).exclude(pk=user.pk).exists():
                return JsonResponse({"error": "Another account already uses this email."}, status=400)
            user.email = new_email
            user.username = new_email
        if data.get("new_password"):
            if len(data["new_password"]) < 6:
                return JsonResponse({"error": "New password must be at least 6 characters."}, status=400)
            user.set_password(data["new_password"])
            user.save()
            update_session_auth_hash(request, user)
        else:
            user.save()
        prof.save()

    papers_qs = ExamPaper.objects.filter(created_by=user)
    return JsonResponse({
        "profile": {
            "full_name": prof.full_name,
            "designation": prof.designation,
            "institution": prof.institution,
            "department": prof.department,
            "academic_term": prof.academic_term,
            "email": user.email,
            "initials": prof.initials,
        },
        "stats": {
            "papers_count": papers_qs.count(),
            "finalized_count": papers_qs.filter(status=ExamPaper.STATUS_FINALIZED).count(),
            "blueprints_count": Blueprint.objects.filter(created_by=user).count(),
            "questions_added_count": Question.objects.filter(created_by=user).count(),
        },
    })


@require_http_methods(["GET", "POST"])
def api_papers(request):
    if request.method == "GET":
        papers = [_serialize_paper(p, include_details=False) for p in ExamPaper.objects.filter(_owner_filter(request))]
        return JsonResponse({"papers": papers})

    # POST: Create new ExamPaper
    if not request.user.is_authenticated:
        if not request.session.get("trial_mode"):
            return JsonResponse({"error": "Please start Free Trial or sign in first."}, status=403)
        skey = _ensure_session_key(request)
        existing_count = ExamPaper.objects.filter(created_by__isnull=True, trial_session_key=skey).count()
        if existing_count >= TRIAL_PAPER_LIMIT:
            return JsonResponse(
                {
                    "error": f"Free Trial limit reached ({TRIAL_PAPER_LIMIT} papers). Please create a Faculty Account to save unlimited papers.",
                    "trial_limit_reached": True,
                },
                status=403,
            )
    else:
        skey = ""

    data = _json_body(request)
    subject = None
    if data.get("subject_id"):
        subject = Subject.objects.filter(pk=data["subject_id"]).first()

    prof = getattr(request.user, "profile", None) if request.user.is_authenticated else None
    default_inst = prof.institution if prof else "Greenfield Institute of Technology"
    default_dept = f"Department of {prof.department}" if prof else "Department of Computer Science and Engineering"

    sections = data.get("sections_config") or [
        {"name": "Section A: Multiple Choice", "question_type": "MCQ", "count": 5, "compulsory_count": 5, "marks_per_q": 2},
        {"name": "Section B: Short Answer", "question_type": "Short Answer", "count": 4, "compulsory_count": 4, "marks_per_q": 5},
        {"name": "Section C: Long Answer", "question_type": "Long Answer", "count": 2, "compulsory_count": 2, "marks_per_q": 10},
    ]
    calc_total = sum(int(s.get("compulsory_count", s.get("count", 0))) * int(s.get("marks_per_q", 0)) for s in sections)

    paper = ExamPaper.objects.create(
        title=(data.get("title") or "Untitled Examination Paper").strip(),
        subject=subject,
        subject_code_custom=(data.get("subject_code_custom") or "").strip(),
        subject_name_custom=(data.get("subject_name_custom") or "").strip(),
        academic_term=(data.get("academic_term") or "Fall 2026").strip(),
        institution=(data.get("institution") or default_inst).strip(),
        department=(data.get("department") or default_dept).strip(),
        exam_date_shift=(data.get("exam_date_shift") or "").strip(),
        total_marks=int(data.get("total_marks") or calc_total),
        duration_mins=int(data.get("duration_mins") or 90),
        passing_marks=int(data.get("passing_marks") or max(1, round((int(data.get("total_marks") or calc_total)) * 0.4))),
        negative_marking=bool(data.get("negative_marking", False)),
        sections_config=sections,
        difficulty_mix=data.get("difficulty_mix") or {"Easy": 30, "Medium": 50, "Hard": 20},
        bloom_mix=data.get("bloom_mix")
        or {"Remember": 15, "Understand": 25, "Apply": 30, "Analyze": 20, "Evaluate": 10},
        created_by=request.user if request.user.is_authenticated else None,
        trial_session_key="" if request.user.is_authenticated else skey,
    )
    return JsonResponse({"paper": _serialize_paper(paper)}, status=201)


@require_http_methods(["GET", "PATCH", "DELETE"])
def api_paper_detail(request, paper_id):
    paper = _get_accessible_paper(request, paper_id)

    if request.method == "GET":
        return JsonResponse({"paper": _serialize_paper(paper)})

    if request.method == "DELETE":
        paper.delete()
        return JsonResponse({"ok": True})

    data = _json_body(request)
    editable_fields = [
        "title",
        "subject_code_custom",
        "subject_name_custom",
        "academic_term",
        "institution",
        "department",
        "exam_date_shift",
        "total_marks",
        "duration_mins",
        "passing_marks",
        "negative_marking",
        "sections_config",
        "difficulty_mix",
        "bloom_mix",
        "set_label",
        "include_university_header",
        "include_marking_scheme",
        "shuffle_questions",
        "status",
    ]
    if "subject_id" in data:
        paper.subject = Subject.objects.filter(pk=data["subject_id"]).first() if data["subject_id"] else None

    for field in editable_fields:
        if field in data:
            setattr(paper, field, data[field])

    paper.save()
    return JsonResponse({"paper": _serialize_paper(paper)})


@require_http_methods(["POST"])
def api_paper_duplicate(request, paper_id):
    src = _get_accessible_paper(request, paper_id)
    if not request.user.is_authenticated:
        skey = _ensure_session_key(request)
        if ExamPaper.objects.filter(created_by__isnull=True, trial_session_key=skey).count() >= TRIAL_PAPER_LIMIT:
            return JsonResponse(
                {"error": "Free Trial limit (2 papers) reached. Register to duplicate more papers.", "trial_limit_reached": True},
                status=403,
            )
    else:
        skey = ""

    copy_paper = ExamPaper.objects.create(
        title=f"{src.title} (Copy)",
        subject=src.subject,
        subject_code_custom=src.subject_code_custom,
        subject_name_custom=src.subject_name_custom,
        academic_term=src.academic_term,
        institution=src.institution,
        department=src.department,
        exam_date_shift=src.exam_date_shift,
        total_marks=src.total_marks,
        duration_mins=src.duration_mins,
        passing_marks=src.passing_marks,
        negative_marking=src.negative_marking,
        sections_config=src.sections_config,
        difficulty_mix=src.difficulty_mix,
        bloom_mix=src.bloom_mix,
        set_label=src.set_label,
        include_university_header=src.include_university_header,
        include_marking_scheme=src.include_marking_scheme,
        shuffle_questions=src.shuffle_questions,
        general_instructions=src.general_instructions,
        logo=src.logo,
        status=ExamPaper.STATUS_DRAFT,
        created_by=request.user if request.user.is_authenticated else None,
        trial_session_key="" if request.user.is_authenticated else skey,
    )
    for pq in src.paper_questions.all():
        PaperQuestion.objects.create(
            paper=copy_paper,
            source_question=pq.source_question,
            section_index=pq.section_index,
            section_name=pq.section_name,
            order=pq.order,
            topic=pq.topic,
            text=pq.text,
            question_type=pq.question_type,
            difficulty=pq.difficulty,
            bloom_level=pq.bloom_level,
            marks=pq.marks,
            options=pq.options,
            correct_answer=pq.correct_answer,
            marking_scheme=pq.marking_scheme,
            is_compulsory=pq.is_compulsory,
            is_ai_generated=pq.is_ai_generated,
        )
    return JsonResponse({"paper": _serialize_paper(copy_paper)}, status=201)


@require_http_methods(["POST"])
def api_paper_upload_logo(request, paper_id):
    paper = _get_accessible_paper(request, paper_id)
    logo_file = request.FILES.get("logo")
    if not logo_file:
        return JsonResponse({"error": "No logo file provided."}, status=400)
    paper.logo = logo_file
    paper.save()
    return JsonResponse({"logo_url": paper.logo.url, "paper": _serialize_paper(paper)})


@require_http_methods(["POST", "DELETE"])
def api_paper_ingest_syllabus(request, paper_id):
    paper = _get_accessible_paper(request, paper_id)

    if request.method == "DELETE":
        doc_id = request.GET.get("doc_id")
        if doc_id:
            paper.syllabus_docs.filter(pk=doc_id).delete()
        return JsonResponse({"paper": _serialize_paper(paper)})

    files = request.FILES.getlist("files")
    if not files and request.FILES.get("file"):
        files = [request.FILES["file"]]
    source_url = (request.POST.get("source_url") or "").strip()
    pasted_text = (request.POST.get("pasted_text") or "").strip()

    if not files and not source_url and not pasted_text:
        return JsonResponse({"error": "Please upload PDF/DOCX/TXT files, paste syllabus text, or provide a URL."}, status=400)

    created_docs = []
    skey = "" if request.user.is_authenticated else _ensure_session_key(request)

    for f in files:
        extracted = extract_text_from_upload(uploaded_file=f)
        topics = extract_topics_from_text(extracted)
        doc = SyllabusDocument.objects.create(
            paper=paper,
            subject=paper.subject,
            title=f.name,
            file=f,
            raw_text=extracted,
            extracted_topics=topics,
            created_by=request.user if request.user.is_authenticated else None,
            trial_session_key=skey,
        )
        created_docs.append(doc.to_dict())

    if pasted_text or source_url:
        extracted = extract_text_from_upload(source_url=source_url, pasted_text=pasted_text)
        if extracted:
            topics = extract_topics_from_text(extracted)
            title = source_url if source_url and not pasted_text else "Pasted Syllabus & Notes"
            doc = SyllabusDocument.objects.create(
                paper=paper,
                subject=paper.subject,
                title=title[:190],
                source_url=source_url,
                raw_text=extracted,
                extracted_topics=topics,
                created_by=request.user if request.user.is_authenticated else None,
                trial_session_key=skey,
            )
            created_docs.append(doc.to_dict())

    return JsonResponse({"created": created_docs, "paper": _serialize_paper(paper)})


@require_http_methods(["POST"])
def api_paper_generate(request, paper_id):
    paper = _get_accessible_paper(request, paper_id)
    data = _json_body(request)

    if "sections_config" in data:
        paper.sections_config = data["sections_config"]
    if "difficulty_mix" in data:
        paper.difficulty_mix = data["difficulty_mix"]
    if "bloom_mix" in data:
        paper.bloom_mix = data["bloom_mix"]
    paper.save()

    sections = paper.sections_config or []
    if not sections:
        return JsonResponse({"error": "Please define at least one section in Step 1 first."}, status=400)

    bank_qs = Question.objects.filter(_accessible_questions_filter(request))
    if paper.subject_id:
        bank_questions = list(bank_qs.filter(subject_id=paper.subject_id))
    elif paper.subject_name_custom:
        custom_q = paper.subject_name_custom.strip()
        bank_questions = list(
            bank_qs.filter(Q(subject__name__icontains=custom_q) | Q(topic__icontains=custom_q))
        )
    else:
        bank_questions = list(bank_qs)

    syllabus_docs = list(paper.syllabus_docs.all())
    syllabus_text = "\n".join(d.raw_text for d in syllabus_docs if d.raw_text)
    syllabus_topics = []
    for d in syllabus_docs:
        syllabus_topics.extend(d.extracted_topics or [])
    if not syllabus_topics and paper.subject and paper.subject.units:
        syllabus_topics = list(paper.subject.units)
    if not syllabus_topics and paper.subject_name_custom:
        syllabus_topics = [paper.subject_name_custom]

    if paper.subject:
        subject_label = f"{paper.subject.code} {paper.subject.name}"
    elif paper.subject_code_custom and paper.subject_name_custom:
        subject_label = f"{paper.subject_code_custom} {paper.subject_name_custom}"
    else:
        subject_label = paper.subject_name_custom or paper.subject_code_custom or paper.title

    generated = recommend_paper_questions(
        sections_config=sections,
        bank_questions=bank_questions,
        subject_label=subject_label,
        syllabus_topics=syllabus_topics,
        syllabus_text=syllabus_text,
        difficulty_mix=paper.difficulty_mix,
        bloom_mix=paper.bloom_mix,
    )

    paper.paper_questions.all().delete()
    for item in generated:
        PaperQuestion.objects.create(
            paper=paper,
            source_question_id=item["source_question_id"],
            section_index=item["section_index"],
            section_name=item["section_name"],
            order=item["order"],
            topic=item["topic"],
            text=item["text"],
            question_type=item["question_type"],
            difficulty=item["difficulty"],
            bloom_level=item["bloom_level"],
            marks=item["marks"],
            options=item["options"],
            correct_answer=item["correct_answer"],
            marking_scheme=item["marking_scheme"],
            is_compulsory=item["is_compulsory"],
            is_ai_generated=item["is_ai_generated"],
        )

    return JsonResponse({"paper": _serialize_paper(paper)})


@require_http_methods(["PATCH", "DELETE"])
def api_paper_question_detail(request, paper_id, pq_id):
    paper = _get_accessible_paper(request, paper_id)
    pq = get_object_or_404(PaperQuestion, pk=pq_id, paper=paper)

    if request.method == "DELETE":
        pq.delete()
        return JsonResponse({"paper": _serialize_paper(paper)})

    data = _json_body(request)
    for field in ["text", "topic", "difficulty", "bloom_level", "marks", "options", "correct_answer", "marking_scheme", "is_compulsory"]:
        if field in data:
            setattr(pq, field, data[field])
    pq.save()
    return JsonResponse({"paper": _serialize_paper(paper)})


@require_http_methods(["POST"])
def api_paper_question_replace(request, paper_id, pq_id):
    """Replace or AI-regenerate a specific question in the active paper."""
    paper = _get_accessible_paper(request, paper_id)
    pq = get_object_or_404(PaperQuestion, pk=pq_id, paper=paper)
    data = _json_body(request)
    mode = data.get("mode", "regenerate")

    existing_texts = [{"id": item.id, "text": item.text, "source": "Active Paper"} for item in paper.paper_questions.all()]
    syllabus_docs = list(paper.syllabus_docs.all())
    syllabus_text = "\n".join(d.raw_text for d in syllabus_docs if d.raw_text)
    if paper.subject:
        subject_label = f"{paper.subject.code} {paper.subject.name}"
    elif paper.subject_code_custom and paper.subject_name_custom:
        subject_label = f"{paper.subject_code_custom} {paper.subject_name_custom}"
    else:
        subject_label = paper.subject_name_custom or paper.subject_code_custom or paper.title

    if mode == "bank":
        base_candidates = Question.objects.filter(
            _accessible_questions_filter(request),
            question_type=pq.question_type,
        )
        if paper.subject_id:
            candidates = list(base_candidates.filter(subject_id=paper.subject_id)) + list(
                base_candidates.exclude(subject_id=paper.subject_id)
            )
        else:
            candidates = list(base_candidates)
        for cand in candidates:
            if cand.id == pq.source_question_id:
                continue
            dup = find_semantic_duplicates(cand.text, existing_texts, threshold=0.65)
            if not dup["is_duplicate"]:
                pq.source_question = cand
                pq.topic = cand.topic
                pq.text = cand.text
                pq.difficulty = cand.difficulty
                pq.bloom_level = cand.bloom_level
                pq.options = cand.options or []
                pq.correct_answer = cand.correct_answer
                pq.marking_scheme = cand.marking_scheme
                pq.is_ai_generated = cand.is_ai_generated
                pq.save()
                return JsonResponse({"paper": _serialize_paper(paper)})

    gen = generate_contextual_question(
        subject_label=subject_label,
        topic=pq.topic,
        q_type=pq.question_type,
        difficulty=pq.difficulty,
        bloom_level=pq.bloom_level,
        marks=pq.marks,
        syllabus_text=syllabus_text,
        variant_seed=random.randint(1, 99),
    )
    pq.source_question = None
    pq.text = gen["text"]
    pq.options = gen["options"]
    pq.correct_answer = gen["correct_answer"]
    pq.marking_scheme = gen["marking_scheme"]
    pq.is_ai_generated = True
    pq.save()
    return JsonResponse({"paper": _serialize_paper(paper)})


@require_http_methods(["POST"])
def api_paper_add_bank_question(request, paper_id):
    paper = _get_accessible_paper(request, paper_id)
    data = _json_body(request)
    question = get_object_or_404(Question, pk=data.get("question_id"))
    force = bool(data.get("force", False))

    existing = [{"id": q.id, "text": q.text, "source": "Active Paper"} for q in paper.paper_questions.all()]
    dup = find_semantic_duplicates(question.text, existing, threshold=0.60)
    if dup["is_duplicate"] and not force:
        return JsonResponse(
            {
                "duplicate_warning": True,
                "max_similarity": dup["max_similarity"],
                "matches": dup["matches"],
                "message": f"Semantic duplicate detected ({dup['max_similarity']}% similarity with an existing question in this paper).",
            },
            status=409,
        )

    sec_idx = int(data.get("section_index", 0))
    sections = paper.sections_config or []
    sec_name = sections[sec_idx]["name"] if sec_idx < len(sections) else f"Section: {question.question_type}"
    next_order = paper.paper_questions.filter(section_index=sec_idx).count() + 1

    PaperQuestion.objects.create(
        paper=paper,
        source_question=question,
        section_index=sec_idx,
        section_name=sec_name,
        order=next_order,
        topic=question.topic,
        text=question.text,
        question_type=question.question_type,
        difficulty=question.difficulty,
        bloom_level=question.bloom_level,
        marks=question.marks,
        options=question.options or [],
        correct_answer=question.correct_answer,
        marking_scheme=question.marking_scheme,
        is_compulsory=True,
        is_ai_generated=question.is_ai_generated,
    )
    return JsonResponse({"paper": _serialize_paper(paper)})


@require_http_methods(["POST"])
def api_paper_shuffle(request, paper_id):
    paper = _get_accessible_paper(request, paper_id)
    data = _json_body(request)
    new_set = data.get("set_label") or ("SET B" if paper.set_label == "SET A" else "SET A")
    paper.set_label = new_set
    paper.shuffle_questions = True
    paper.save()

    by_sec = {}
    for pq in paper.paper_questions.all():
        by_sec.setdefault(pq.section_index, []).append(pq)
    for sec_idx, items in by_sec.items():
        random.shuffle(items)
        for idx, item in enumerate(items, start=1):
            item.order = idx
            item.save()

    return JsonResponse({"paper": _serialize_paper(paper)})


@require_http_methods(["GET", "POST"])
def api_questions(request):
    if request.method == "GET":
        qs = Question.objects.filter(_accessible_questions_filter(request)).select_related("subject")
        if request.GET.get("subject_id"):
            qs = qs.filter(subject_id=request.GET["subject_id"])
        if request.GET.get("difficulty"):
            qs = qs.filter(difficulty=request.GET["difficulty"])
        if request.GET.get("question_type"):
            qs = qs.filter(question_type=request.GET["question_type"])
        if request.GET.get("bloom_level"):
            qs = qs.filter(bloom_level=request.GET["bloom_level"])
        search = (request.GET.get("q") or "").strip()
        if search:
            qs = qs.filter(Q(text__icontains=search) | Q(topic__icontains=search))
        return JsonResponse({"questions": [q.to_dict() for q in qs]})

    data = _json_body(request)
    text = (data.get("text") or "").strip()
    if not text:
        return JsonResponse({"error": "Question text is required."}, status=400)

    if not data.get("force"):
        corpus = [{"id": q.id, "text": q.text, "source": f"Bank ({q.subject.code})"} for q in Question.objects.all()]
        dup = find_semantic_duplicates(text, corpus, threshold=0.60)
        if dup["is_duplicate"]:
            return JsonResponse(
                {"duplicate_warning": True, "max_similarity": dup["max_similarity"], "matches": dup["matches"]},
                status=409,
            )

    subject = Subject.objects.filter(pk=data.get("subject_id")).first() if data.get("subject_id") else None
    if subject is None and (data.get("custom_subject_name") or "").strip():
        cname = data["custom_subject_name"].strip()
        ccode = (data.get("custom_subject_code") or cname[:6].upper().replace(" ", "")).strip()
        subject, _ = Subject.objects.get_or_create(
            code=ccode,
            defaults={"name": cname, "department": "General Academics"},
        )
    if subject is None:
        subject = Subject.objects.first()
    q = Question.objects.create(
        subject=subject,
        topic=(data.get("topic") or "General").strip(),
        text=text,
        question_type=data.get("question_type") or "Short Answer",
        difficulty=data.get("difficulty") or "Medium",
        bloom_level=data.get("bloom_level") or "Understand",
        marks=int(data.get("marks") or 5),
        options=data.get("options") or [],
        correct_answer=data.get("correct_answer") or "",
        marking_scheme=data.get("marking_scheme") or "",
        is_verified=True,
        created_by=request.user if request.user.is_authenticated else None,
    )
    return JsonResponse({"question": q.to_dict()}, status=201)


@require_http_methods(["POST"])
def api_check_duplicate(request):
    data = _json_body(request)
    text = (data.get("text") or "").strip()
    corpus = [{"id": q.id, "text": q.text, "source": f"Bank ({q.subject.code})"} for q in Question.objects.all()]
    if data.get("paper_id"):
        paper = ExamPaper.objects.filter(_owner_filter(request), pk=data["paper_id"]).first()
        if paper:
            for pq in paper.paper_questions.all():
                corpus.append({"id": pq.id, "text": pq.text, "source": "Active Paper"})
    result = find_semantic_duplicates(text, corpus, threshold=0.45)
    return JsonResponse(result)


@require_http_methods(["GET", "POST"])
def api_blueprints(request):
    if not request.user.is_authenticated:
        return JsonResponse(
            {"error": "Blueprints are available only for registered faculty accounts."},
            status=403,
        )
    if request.method == "GET":
        bps = Blueprint.objects.filter(Q(is_preset=True) | _owner_filter(request))
        return JsonResponse({"blueprints": [b.to_dict() for b in bps]})

    data = _json_body(request)
    title = (data.get("title") or "").strip()
    if not title:
        return JsonResponse({"error": "Blueprint title is required."}, status=400)
    bp = Blueprint.objects.create(
        title=title,
        subject=Subject.objects.filter(pk=data.get("subject_id")).first() if data.get("subject_id") else None,
        total_marks=int(data.get("total_marks") or 50),
        duration_mins=int(data.get("duration_mins") or 90),
        passing_marks=int(data.get("passing_marks") or 20),
        negative_marking=bool(data.get("negative_marking", False)),
        sections_config=data.get("sections_config") or [],
        difficulty_weights=data.get("difficulty_weights") or {"Easy": 30, "Medium": 50, "Hard": 20},
        bloom_weights=data.get("bloom_weights") or {},
        created_by=request.user,
        trial_session_key="",
    )
    return JsonResponse({"blueprint": bp.to_dict()}, status=201)


@require_http_methods(["DELETE"])
def api_blueprint_detail(request, bp_id):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Authentication required."}, status=403)
    bp = get_object_or_404(Blueprint.objects.filter(_owner_filter(request), is_preset=False), pk=bp_id)
    bp.delete()
    return JsonResponse({"ok": True})


@require_http_methods(["GET"])
def export_paper_pdf(request, paper_id):
    paper = _get_accessible_paper(request, paper_id)
    pdf_buffer = generate_paper_pdf(paper, list(paper.paper_questions.all()))
    safe_name = "".join(c if c.isalnum() or c in "-_ " else "_" for c in (paper.title or "ExamPaper")).strip().replace(" ", "_")
    response = HttpResponse(pdf_buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{safe_name}_{paper.set_label.replace(" ", "")}.pdf"'
    return response


@require_http_methods(["GET"])
def export_paper_docx(request, paper_id):
    paper = _get_accessible_paper(request, paper_id)
    docx_buffer = generate_paper_docx(paper, list(paper.paper_questions.all()))
    safe_name = "".join(c if c.isalnum() or c in "-_ " else "_" for c in (paper.title or "ExamPaper")).strip().replace(" ", "_")
    response = HttpResponse(
        docx_buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    response["Content-Disposition"] = f'attachment; filename="{safe_name}_{paper.set_label.replace(" ", "")}.docx"'
    return response


@require_http_methods(["POST"])
def api_paper_feedback(request, paper_id):
    paper = _get_accessible_paper(request, paper_id)
    data = _json_body(request)
    PaperFeedback.objects.create(
        paper=paper,
        rating=int(data.get("rating") or 5),
        comments=(data.get("comments") or "").strip(),
        export_format=(data.get("export_format") or "PDF").strip(),
    )
    return JsonResponse({"ok": True})
