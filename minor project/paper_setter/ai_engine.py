"""
AI & NLP Processing Engine for ExamForge.

Provides:
- Syllabus/Notes ingestion from PDF, DOCX, TXT, URLs, and raw text
- TF-IDF keyword and topic extraction
- Semantic duplicate detection via TF-IDF n-gram cosine similarity
- AI-assisted question recommendation & contextual synthesis (with optional LLM API integration)
- Difficulty & Bloom's taxonomy paper auditing
"""
import html
import io
import json
import os
import re
import zipfile
from collections import Counter

import numpy as np
import requests
from docx import Document
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "your", "are", "was",
    "were", "will", "have", "has", "had", "not", "but", "what", "which", "when", "where",
    "how", "why", "who", "all", "any", "can", "may", "such", "their", "there", "these",
    "those", "about", "between", "under", "over", "unit", "module", "chapter", "lecture",
    "notes", "syllabus", "course", "subject", "paper", "exam", "marks", "question",
    "questions", "explain", "define", "describe", "discuss", "write", "short", "long",
    "following", "using", "based", "system", "systems", "concept", "concepts", "part",
}

BLOOM_VERBS = {
    "Remember": ["Define", "List", "State", "Identify", "Recall"],
    "Understand": ["Explain", "Summarize", "Classify", "Compare", "Illustrate"],
    "Apply": ["Demonstrate", "Solve", "Implement", "Construct", "Apply"],
    "Analyze": ["Analyze", "Differentiate", "Examine", "Deconstruct", "Compare and contrast"],
    "Evaluate": ["Evaluate", "Justify", "Critique", "Assess", "Recommend"],
}


def extract_text_from_upload(uploaded_file=None, source_url="", pasted_text=""):
    """Extract plain text from any uploaded file (PDF, DOCX, PPTX, XLSX, TXT, HTML, etc.), URL, or pasted notes."""
    chunks = []
    if pasted_text and pasted_text.strip():
        chunks.append(pasted_text.strip())

    if uploaded_file is not None:
        filename = (uploaded_file.name or "").lower()
        raw_bytes = uploaded_file.read()
        uploaded_file.seek(0)
        extracted_file_text = ""
        try:
            if filename.endswith(".pdf"):
                reader = PdfReader(io.BytesIO(raw_bytes))
                pages = [page.extract_text() or "" for page in reader.pages]
                extracted_file_text = "\n".join(pages).strip()
            elif filename.endswith(".docx"):
                doc = Document(io.BytesIO(raw_bytes))
                paras = [p.text for p in doc.paragraphs if p.text.strip()]
                extracted_file_text = "\n".join(paras).strip()
            elif filename.endswith((".pptx", ".xlsx", ".odt", ".odp", ".ods")):
                with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                    xml_parts = []
                    for member in zf.namelist():
                        if member.endswith(".xml"):
                            xml_raw = zf.read(member).decode("utf-8", errors="ignore")
                            xml_clean = html.unescape(re.sub(r"<[^>]+>", " ", xml_raw))
                            xml_parts.append(re.sub(r"\s+", " ", xml_clean).strip())
                    extracted_file_text = "\n".join(p for p in xml_parts if p)
            else:
                try:
                    decoded = raw_bytes.decode("utf-8").strip()
                except UnicodeDecodeError:
                    decoded = raw_bytes.decode("latin-1", errors="ignore").strip()
                if filename.endswith((".html", ".htm", ".xml")):
                    decoded = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", decoded, flags=re.S | re.I)
                    decoded = html.unescape(re.sub(r"<[^>]+>", " ", decoded))
                # Keep readable printable text if arbitrary binary file was uploaded
                printable = re.findall(r"[A-Za-z0-9][A-Za-z0-9\s.,;:/()\-_+'\"?!]{3,}", decoded)
                extracted_file_text = "\n".join(printable).strip() if "\x00" in decoded else decoded
        except Exception:
            base_name = os.path.splitext(os.path.basename(uploaded_file.name or "Uploaded Syllabus"))[0]
            extracted_file_text = base_name.replace("_", " ").replace("-", " ")

        if not extracted_file_text:
            base_name = os.path.splitext(os.path.basename(uploaded_file.name or "Syllabus Document"))[0]
            extracted_file_text = base_name.replace("_", " ").replace("-", " ")
        chunks.append(extracted_file_text)

    if source_url and source_url.strip():
        try:
            resp = requests.get(
                source_url.strip(),
                timeout=8,
                headers={"User-Agent": "ExamForge/1.0 (+academic-syllabus-ingestor)"},
            )
            if resp.ok:
                cleaned = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", resp.text, flags=re.S | re.I)
                cleaned = re.sub(r"<[^>]+>", " ", cleaned)
                cleaned = html.unescape(re.sub(r"\s+", " ", cleaned)).strip()
                if cleaned:
                    chunks.append(cleaned[:15000])
        except Exception:
            pass

    return "\n\n".join(c for c in chunks if c)


def extract_topics_from_text(text, max_topics=12):
    """Extract key syllabus topics using heading detection and TF-IDF n-grams."""
    if not text or not text.strip():
        return []

    topics = []
    seen = set()

    # 1. Line-based unit/topic heading heuristics
    for line in text.splitlines():
        line_clean = re.sub(r"^(unit|module|chapter|topic)\s*[-:\dIVX]*\s*[:.\-]?\s*", "", line.strip(), flags=re.I)
        line_clean = re.sub(r"^[\d.)\-\u2022*]+\s*", "", line_clean).strip(" .:-")
        if 4 <= len(line_clean) <= 65 and len(line_clean.split()) <= 7:
            low = line_clean.lower()
            if low not in seen and not any(w in low for w in ("copyright", "page ", "http", "www.")):
                seen.add(low)
                topics.append(line_clean)
                if len(topics) >= max_topics // 2:
                    break

    # 2. TF-IDF phrase scoring across sentences/chunks
    sentences = [s.strip() for s in re.split(r"[.\n;]+", text) if len(s.strip()) > 12]
    if sentences:
        try:
            vec = TfidfVectorizer(
                ngram_range=(1, 2),
                stop_words="english",
                max_features=80,
                token_pattern=r"(?u)\b[A-Za-z][A-Za-z0-9\-]{2,}\b",
            )
            mat = vec.fit_transform(sentences)
            scores = np.asarray(mat.sum(axis=0)).ravel()
            terms = vec.get_feature_names_out()
            ranked = sorted(zip(terms, scores), key=lambda x: x[1], reverse=True)
            for term, _ in ranked:
                low = term.lower()
                if low in STOP_WORDS or low in seen:
                    continue
                if any(part in STOP_WORDS for part in low.split()):
                    continue
                seen.add(low)
                topics.append(term.title())
                if len(topics) >= max_topics:
                    break
        except ValueError:
            pass

    if not topics:
        words = [
            w for w in re.findall(r"\b[A-Za-z][A-Za-z0-9\-]{3,}\b", text)
            if w.lower() not in STOP_WORDS
        ]
        for word, _ in Counter(words).most_common(max_topics):
            if word.lower() not in seen:
                seen.add(word.lower())
                topics.append(word.title())

    return topics[:max_topics]


def find_semantic_duplicates(candidate_text, corpus_items, threshold=0.58):
    """
    Compare candidate_text against existing questions using TF-IDF n-gram cosine similarity
    plus normalized token Jaccard overlap.

    corpus_items: iterable of dicts with keys {'id', 'text', 'source'}
    """
    candidate_clean = (candidate_text or "").strip()
    items = [item for item in corpus_items if (item.get("text") or "").strip()]
    if not candidate_clean or not items:
        return {"is_duplicate": False, "max_similarity": 0.0, "matches": []}

    texts = [candidate_clean] + [item["text"].strip() for item in items]
    try:
        vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
        tfidf = vec.fit_transform(texts)
        cos_scores = cosine_similarity(tfidf[0:1], tfidf[1:]).ravel()
    except ValueError:
        cos_scores = np.zeros(len(items))

    cand_tokens = {
        w for w in re.findall(r"\b[a-z0-9]+\b", candidate_clean.lower()) if w not in STOP_WORDS
    }

    matches = []
    for idx, item in enumerate(items):
        item_tokens = {
            w for w in re.findall(r"\b[a-z0-9]+\b", item["text"].lower()) if w not in STOP_WORDS
        }
        union = cand_tokens | item_tokens
        jaccard = (len(cand_tokens & item_tokens) / len(union)) if union else 0.0
        combined = float(max(cos_scores[idx], 0.7 * cos_scores[idx] + 0.3 * jaccard))
        if combined >= threshold:
            matches.append({
                "id": item.get("id"),
                "text": item["text"],
                "source": item.get("source", "Question Bank"),
                "similarity": round(combined * 100, 1),
            })

    matches.sort(key=lambda m: m["similarity"], reverse=True)
    max_sim = matches[0]["similarity"] if matches else round(float(np.max(cos_scores) * 100), 1)
    return {
        "is_duplicate": bool(matches and matches[0]["similarity"] >= 65.0),
        "max_similarity": max_sim,
        "matches": matches[:5],
    }


def _try_llm_generate_question(subject_label, topic, q_type, difficulty, bloom, marks, syllabus_excerpt):
    """Optional external LLM API hook when GEMINI_API_KEY is configured."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    prompt = (
        f"Create 1 university exam question for {subject_label} on topic '{topic}'. "
        f"Type: {q_type}. Difficulty: {difficulty}. Bloom level: {bloom}. Marks: {marks}. "
        f"Syllabus context: {syllabus_excerpt[:1200]}. "
        "Return strict JSON with keys: text, options (list of 4 strings if MCQ else []), "
        "correct_answer, marking_scheme."
    )
    try:
        resp = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}",
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=10,
        )
        if resp.ok:
            raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            match = re.search(r"\{.*\}", raw, flags=re.S)
            if match:
                data = json.loads(match.group(0))
                if data.get("text"):
                    return data
    except Exception:
        pass
    return None


def generate_contextual_question(
    subject_label,
    topic,
    q_type,
    difficulty,
    bloom_level,
    marks,
    syllabus_text="",
    variant_seed=0,
):
    """Generate a structured, Bloom-aligned question from syllabus context."""
    topic_clean = (topic or subject_label or "Core Concepts").strip()
    llm_result = _try_llm_generate_question(
        subject_label, topic_clean, q_type, difficulty, bloom_level, marks, syllabus_text
    )
    if llm_result:
        return {
            "topic": topic_clean,
            "text": llm_result["text"],
            "question_type": q_type,
            "difficulty": difficulty,
            "bloom_level": bloom_level,
            "marks": marks,
            "options": llm_result.get("options", []) if q_type == "MCQ" else [],
            "correct_answer": llm_result.get("correct_answer", ""),
            "marking_scheme": llm_result.get("marking_scheme", ""),
            "is_ai_generated": True,
        }

    verbs = BLOOM_VERBS.get(bloom_level, BLOOM_VERBS["Understand"])
    verb = verbs[variant_seed % len(verbs)]

    if q_type == "MCQ":
        stems = [
            f"Which of the following best characterizes the primary mechanism of {topic_clean} in {subject_label}?",
            f"In the context of {subject_label}, what is the key outcome when applying {topic_clean}?",
            f"Which statement accurately evaluates a core trade-off associated with {topic_clean}?",
        ]
        text = stems[variant_seed % len(stems)]
        options = [
            f"Ensures structured optimization and predictable behavior across {topic_clean} workflows",
            f"Eliminates all memory and runtime overhead unconditionally in every scenario",
            f"Bypasses validation and synchronization steps to reduce instruction count",
            f"Restricts execution strictly to single-threaded static allocations",
        ]
        correct = options[0]
        rubric = f"100% ({marks}M) for selecting Option A; 0M for incorrect choices."
        return {
            "topic": topic_clean,
            "text": text,
            "question_type": "MCQ",
            "difficulty": difficulty,
            "bloom_level": bloom_level,
            "marks": marks,
            "options": options,
            "correct_answer": correct,
            "marking_scheme": rubric,
            "is_ai_generated": True,
        }

    if q_type == "Short Answer":
        stems = [
            f"{verb} the significance of {topic_clean} in {subject_label} with a concise practical example.",
            f"{verb} how {topic_clean} operates and list two key advantages or constraints.",
            f"{verb} the role of {topic_clean} within {subject_label} and highlight one common pitfall.",
        ]
        rubric = (
            f"Core definition & concept clarity ({max(1, marks // 2)}M); "
            f"example/explanation ({marks - max(1, marks // 2)}M)."
        )
        return {
            "topic": topic_clean,
            "text": stems[variant_seed % len(stems)],
            "question_type": "Short Answer",
            "difficulty": difficulty,
            "bloom_level": bloom_level,
            "marks": marks,
            "options": [],
            "correct_answer": f"Key points covering {topic_clean} principle, workflow, and example.",
            "marking_scheme": rubric,
            "is_ai_generated": True,
        }

    if q_type == "Case-Based":
        stems = [
            (
                f"Case Study ({topic_clean}): A real-world academic/industry scenario in {subject_label} experiences bottlenecks "
                f"related to {topic_clean}. (a) Identify the core root cause using {topic_clean} principles. "
                f"(b) {verb} an actionable solution and justify your architectural or analytical choices."
            ),
            (
                f"Case Scenario ({topic_clean}): Suppose an organization implementing {subject_label} encounters conflicting "
                f"constraints while deploying {topic_clean}. (a) Diagnose the trade-offs involved. "
                f"(b) {verb} how {topic_clean} resolves the scenario with measurable improvements."
            ),
        ]
        p1 = max(1, round(marks * 0.4))
        p2 = max(1, marks - p1)
        rubric = f"Case diagnosis & root-cause analysis ({p1}M); proposed solution & justification ({p2}M)."
        return {
            "topic": topic_clean,
            "text": stems[variant_seed % len(stems)],
            "question_type": "Case-Based",
            "difficulty": difficulty,
            "bloom_level": bloom_level,
            "marks": marks,
            "options": [],
            "correct_answer": f"Structured case diagnosis and applied solution using {topic_clean}.",
            "marking_scheme": rubric,
            "is_ai_generated": True,
        }

    # Long Answer
    stems = [
        f"{verb} {topic_clean} in detail for {subject_label}. Illustrate its architecture or algorithm with a neat labeled diagram and discuss time/space or operational trade-offs.",
        f"{verb} a comprehensive solution or design scenario utilizing {topic_clean} in {subject_label}. Compare alternative approaches and justify your design choices.",
        f"{verb} the end-to-end working of {topic_clean} with step-by-step execution trace, edge cases, and real-world academic applications.",
    ]
    p1 = max(1, round(marks * 0.3))
    p2 = max(1, round(marks * 0.4))
    p3 = max(1, marks - p1 - p2)
    rubric = (
        f"Conceptual framework/diagram ({p1}M); detailed algorithm or analysis ({p2}M); "
        f"trade-offs & edge cases ({p3}M)."
    )
    return {
        "topic": topic_clean,
        "text": stems[variant_seed % len(stems)],
        "question_type": "Long Answer",
        "difficulty": difficulty,
        "bloom_level": bloom_level,
        "marks": marks,
        "options": [],
        "correct_answer": f"Structured multi-part explanation of {topic_clean} with diagram and comparative analysis.",
        "marking_scheme": rubric,
        "is_ai_generated": True,
    }


def _pick_target_sequence(weights_dict, total_count, default_order):
    """Expand percentage weights into a balanced sequence of length total_count."""
    if total_count <= 0:
        return []
    cleaned = {k: max(0, int(weights_dict.get(k, 0))) for k in default_order}
    total_w = sum(cleaned.values())
    if total_w <= 0:
        return [default_order[i % len(default_order)] for i in range(total_count)]

    counts = {k: int(round((cleaned[k] / total_w) * total_count)) for k in default_order}
    while sum(counts.values()) < total_count:
        top_key = max(default_order, key=lambda k: cleaned[k])
        counts[top_key] += 1
    while sum(counts.values()) > total_count:
        non_zero = [k for k in default_order if counts[k] > 0]
        drop_key = min(non_zero, key=lambda k: cleaned[k])
        counts[drop_key] -= 1

    seq = []
    for k in default_order:
        seq.extend([k] * counts[k])
    return seq


def recommend_paper_questions(
    sections_config,
    bank_questions,
    subject_label,
    syllabus_topics,
    syllabus_text="",
    difficulty_mix=None,
    bloom_mix=None,
):
    """
    Assemble an optimal, duplicate-free set of questions for each section
    using bank ranking + AI contextual synthesis when needed.
    """
    difficulty_mix = difficulty_mix or {"Easy": 30, "Medium": 50, "Hard": 20}
    bloom_mix = bloom_mix or {
        "Remember": 15,
        "Understand": 25,
        "Apply": 30,
        "Analyze": 20,
        "Evaluate": 10,
    }

    total_slots = sum(int(sec.get("count", 0)) for sec in sections_config)
    diff_seq = _pick_target_sequence(difficulty_mix, total_slots, ["Easy", "Medium", "Hard"])
    bloom_seq = _pick_target_sequence(
        bloom_mix, total_slots, ["Remember", "Understand", "Apply", "Analyze", "Evaluate"]
    )

    used_bank_ids = set()
    chosen_corpus = []
    results = []
    slot_idx = 0

    topics_pool = list(syllabus_topics or [])
    if not topics_pool:
        topics_pool = [q.topic for q in bank_questions if q.topic] or [subject_label or "Core Concepts"]

    # Precompute syllabus relevance scores for bank questions via TF-IDF
    relevance_map = {}
    if syllabus_text and bank_questions:
        try:
            vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
            mat = vec.fit_transform([syllabus_text] + [f"{q.topic} {q.text}" for q in bank_questions])
            sims = cosine_similarity(mat[0:1], mat[1:]).ravel()
            for idx, q in enumerate(bank_questions):
                relevance_map[q.id] = float(sims[idx])
        except ValueError:
            pass

    for sec_idx, sec in enumerate(sections_config):
        sec_name = sec.get("name") or f"Section {chr(65 + sec_idx)}"
        q_type = sec.get("question_type") or "Short Answer"
        count = int(sec.get("count", 0))
        compulsory_count = min(count, int(sec.get("compulsory_count", count)))
        marks_per_q = int(sec.get("marks_per_q", 5))

        for q_idx in range(count):
            target_diff = diff_seq[slot_idx] if slot_idx < len(diff_seq) else "Medium"
            target_bloom = bloom_seq[slot_idx] if slot_idx < len(bloom_seq) else "Understand"
            is_compulsory = q_idx < compulsory_count
            slot_idx += 1

            # Score candidate bank questions
            candidates = [
                q for q in bank_questions
                if q.id not in used_bank_ids and q.question_type == q_type
            ]
            scored = []
            for q in candidates:
                score = relevance_map.get(q.id, 0.0) * 5.0
                if q.difficulty == target_diff:
                    score += 3.0
                if q.bloom_level == target_bloom:
                    score += 2.0
                if q.marks == marks_per_q:
                    score += 1.5
                if any(t.lower() in (q.topic + " " + q.text).lower() for t in topics_pool):
                    score += 2.0
                scored.append((score, q))
            scored.sort(key=lambda item: item[0], reverse=True)

            picked = None
            for _, cand in scored:
                dup = find_semantic_duplicates(cand.text, chosen_corpus, threshold=0.68)
                if not dup["is_duplicate"]:
                    picked = cand
                    break

            if picked is not None:
                used_bank_ids.add(picked.id)
                chosen_corpus.append({"id": picked.id, "text": picked.text, "source": "Active Paper"})
                results.append({
                    "source_question_id": picked.id,
                    "section_index": sec_idx,
                    "section_name": sec_name,
                    "order": q_idx + 1,
                    "topic": picked.topic,
                    "text": picked.text,
                    "question_type": picked.question_type,
                    "difficulty": picked.difficulty,
                    "bloom_level": picked.bloom_level,
                    "marks": marks_per_q,
                    "options": picked.options or [],
                    "correct_answer": picked.correct_answer,
                    "marking_scheme": picked.marking_scheme,
                    "is_compulsory": is_compulsory,
                    "is_ai_generated": picked.is_ai_generated,
                })
            else:
                topic = topics_pool[(slot_idx - 1) % len(topics_pool)]
                gen = generate_contextual_question(
                    subject_label=subject_label,
                    topic=topic,
                    q_type=q_type,
                    difficulty=target_diff,
                    bloom_level=target_bloom,
                    marks=marks_per_q,
                    syllabus_text=syllabus_text,
                    variant_seed=slot_idx,
                )
                chosen_corpus.append({"id": None, "text": gen["text"], "source": "Active Paper"})
                results.append({
                    "source_question_id": None,
                    "section_index": sec_idx,
                    "section_name": sec_name,
                    "order": q_idx + 1,
                    "topic": gen["topic"],
                    "text": gen["text"],
                    "question_type": gen["question_type"],
                    "difficulty": gen["difficulty"],
                    "bloom_level": gen["bloom_level"],
                    "marks": marks_per_q,
                    "options": gen["options"],
                    "correct_answer": gen["correct_answer"],
                    "marking_scheme": gen["marking_scheme"],
                    "is_compulsory": is_compulsory,
                    "is_ai_generated": True,
                })

    return results


def audit_paper(paper_questions):
    """Compute difficulty distribution, Bloom's taxonomy coverage, and total marks."""
    total_q = len(paper_questions)
    total_marks = sum(int(q.marks) for q in paper_questions)
    compulsory_marks = sum(int(q.marks) for q in paper_questions if q.is_compulsory)

    diff_counts = {"Easy": 0, "Medium": 0, "Hard": 0}
    bloom_counts = {
        "Remember": 0,
        "Understand": 0,
        "Apply": 0,
        "Analyze": 0,
        "Evaluate": 0,
    }
    type_counts = {"MCQ": 0, "Short Answer": 0, "Long Answer": 0, "Case-Based": 0}

    for q in paper_questions:
        if q.difficulty in diff_counts:
            diff_counts[q.difficulty] += 1
        if q.bloom_level in bloom_counts:
            bloom_counts[q.bloom_level] += 1
        if q.question_type in type_counts:
            type_counts[q.question_type] += 1

    diff_pct = {
        k: round((v / total_q) * 100) if total_q else 0
        for k, v in diff_counts.items()
    }

    return {
        "total_questions": total_q,
        "total_marks": total_marks,
        "compulsory_marks": compulsory_marks,
        "difficulty_counts": diff_counts,
        "difficulty_pct": diff_pct,
        "bloom_counts": bloom_counts,
        "type_counts": type_counts,
    }
