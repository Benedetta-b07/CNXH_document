import glob
import json
import os
import re
from difflib import SequenceMatcher


def norm(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


def clean_text(text: str) -> str:
    text = re.sub(r"\r\n?", "\n", text)
    lines = []
    for line in text.split("\n"):
        s = line.strip()
        if not s:
            continue
        s = re.sub(r"^#{1,6}\s*", "", s)
        s = re.sub(r"^[-*•]\s*", "", s)
        s = re.sub(r"^\d+\.\s*(?=[A-D][\.,:\s])", "", s)
        lines.append(s)
    joined = " ".join(lines)
    return re.sub(r"\s+", " ", joined).strip()


def split_options(body: str):
    """Split question body into (question_text, {'A':..., 'B':..., 'C':..., 'D':...})."""

    def find_opt_positions(s: str):
        # Match A./A,/A: or bare A/B/C/D followed by space
        matches = []
        for m in re.finditer(
            r"(?:^|(?<=[\s\.\?\:\"\)\]]))(A|B|C|D)([\.,:]|\s+(?=[A-Za-zÀ-ỹ0-9]))\s*",
            s,
        ):
            matches.append((m.start(), m.end(), m.group(1), m.group(2)))

        by_let = {"A": [], "B": [], "C": [], "D": []}
        for idx, m in enumerate(matches):
            by_let[m[2]].append(idx)

        def non_empty(m1, m2):
            return bool(s[m1[1] : m2[0]].strip())

        def search(seq_letters):
            best = None
            for i in by_let[seq_letters[0]]:
                mA = matches[i]
                bs = [j for j in by_let[seq_letters[1]] if j > i and non_empty(mA, matches[j])]
                if not bs:
                    continue
                for j in bs:
                    mB = matches[j]
                    cs = [k for k in by_let[seq_letters[2]] if k > j and non_empty(mB, matches[k])]
                    if not cs:
                        continue
                    for k in cs:
                        mC = matches[k]
                        ds = [
                            l
                            for l in by_let[seq_letters[3]]
                            if l > k and non_empty(mC, matches[l]) and bool(s[matches[l][1] :].strip())
                        ]
                        if not ds:
                            continue
                        l = next((x for x in ds if matches[x][3] in (".", ",", ":")), ds[0])
                        mD = matches[l]
                        cand = (mA, mB, mC, mD)
                        # Prefer punctuation markers and avoid splitting inside "C. Mác"
                        score = sum(2 if x[3] in (".", ",", ":") else 0 for x in cand)
                        # Penalize if option C starts with "Mác" (likely "C. Mác")
                        if re.match(r"^Mác\b", s[mC[1] :].strip()):
                            score -= 5
                        if best is None or score > best[0] or (score == best[0] and mA[0] > best[1][0][0]):
                            best = (score, cand)
            return best[1] if best else None

        for seq in (("A", "B", "C", "D"), ("A", "B", "D", "D"), ("A", "B", "C", "B")):
            res = search(seq)
            if res:
                return res
        return None

    pos = find_opt_positions(body)
    if pos:
        mA, mB, mC, mD = pos
        q_text = body[: mA[0]].strip()
        optA = body[mA[1] : mB[0]].strip()
        optB = body[mB[1] : mC[0]].strip()
        optC = body[mC[1] : mD[0]].strip()
        optD = body[mD[1] :].strip()
        return q_text, {"A": optA, "B": optB, "C": optC, "D": optD}

    # Fallback: missing "A." right after "?" or ":" (e.g. Câu 15)
    mB = re.search(r"\sB\s*[\.,:]\s*", body)
    mC = re.search(r"\sC\s*[\.,:]\s*", body[mB.end() :]) if mB else None
    mD = re.search(r"\sD\s*[\.,:]\s*", body[mB.end() + mC.end() :]) if (mB and mC) else None
    if mB and mC and mD:
        c_start = mB.end() + mC.start()
        c_end = mB.end() + mC.end()
        d_start = c_end + mD.start()
        d_end = c_end + mD.end()
        preB = body[: mB.start()].strip()
        split_idx = max(preB.rfind("?"), preB.rfind(":"))
        if split_idx != -1:
            q_text = preB[: split_idx + 1].strip()
            optA = preB[split_idx + 1 :].strip()
            optB = body[mB.end() : c_start].strip()
            optC = body[c_end:d_start].strip()
            optD = body[d_end:].strip()
            return q_text, {"A": optA, "B": optB, "C": optC, "D": optD}

    return body.strip(), {"A": "", "B": "", "C": "", "D": ""}


def parse_sach_vang(md_path: str):
    with open(md_path, "r", encoding="utf-8") as f:
        raw = f.read()

    # Match both "## Chương X" and inline "Chương 6: VẤN ĐỀ..."
    ch_pattern = re.compile(r"(?:^|\s)(?:##\s*)?Chương\s+([1-7])\s*(?:[:\n]|(?=[A-ZÀ-Ỹ]))", re.M)
    ch_matches = list(ch_pattern.finditer(raw))

    questions = []
    warnings = []

    for idx, cm in enumerate(ch_matches):
        ch_num = int(cm.group(1))
        start = cm.end()
        end = ch_matches[idx + 1].start() if idx + 1 < len(ch_matches) else len(raw)
        section = raw[start:end]

        q_pattern = re.compile(r"(?:^|(?<=\s))(?:Câu|Cầu)\s+(\d+)\s*[\.:]\s*")
        q_matches = list(q_pattern.finditer(section))

        for qi, qm in enumerate(q_matches):
            q_num = int(qm.group(1))
            q_start = qm.end()
            q_end = q_matches[qi + 1].start() if qi + 1 < len(q_matches) else len(section)
            chunk = clean_text(section[q_start:q_end])
            q_text, opts = split_options(chunk)
            if not q_text or any(not v for v in opts.values()):
                warnings.append((q_num, ch_num, chunk[:120]))
            questions.append(
                {
                    "source_num": q_num,
                    "chapter": ch_num,
                    "question": q_text,
                    "options": opts,
                    "answer": "",
                    "explanation": "",
                }
            )

    return questions, warnings


def load_existing_questions():
    existing = []
    for path in sorted(glob.glob("data/chapters/q_chuong*.json")):
        with open(path, "r", encoding="utf-8") as f:
            for q in json.load(f):
                enq = norm(q["question"])
                existing.append((q["id"], q["chapter"], enq, len(enq)))
    return existing


def fast_sim(nq: str, lnq: int, enq: str, lenq: int, sm: SequenceMatcher) -> float:
    if lnq == 0 or lenq == 0:
        return 0.0
    # Upper bound on SequenceMatcher ratio based on length
    if 2.0 * min(lnq, lenq) / (lnq + lenq) < 0.80:
        return 0.0
    sm.set_seq1(enq)
    if sm.quick_ratio() < 0.80:
        return 0.0
    return sm.ratio()


def main():
    md_path = os.path.join("raw_md", "SÁCH VÀNG.md")
    sv_questions, warnings = parse_sach_vang(md_path)
    existing = load_existing_questions()

    print(f"Tong so cau boc duoc tu SACH VANG.md: {len(sv_questions)}")
    print(f"So cau co canh bao parse (thieu A/B/C/D): {len(warnings)}")
    for w in warnings[:15]:
        print(f"  [WARN] Cau {w[0]} (Ch{w[1]}): {w[2]}")

    kept = []
    removed = []
    seen_sv = []

    sm = SequenceMatcher(None)
    for item in sv_questions:
        nq = norm(item["question"])
        lnq = len(nq)
        sm.set_seq2(nq)

        best_sim = 0.0
        best_id = ""
        for eid, ech, enq, lenq in existing:
            sim = fast_sim(nq, lnq, enq, lenq, sm)
            if sim > best_sim:
                best_sim = sim
                best_id = eid
                if best_sim >= 0.98:
                    break
        if best_sim < 0.80:
            for prev_num, prev_nq, prev_len in seen_sv:
                sim = fast_sim(nq, lnq, prev_nq, prev_len, sm)
                if sim > best_sim:
                    best_sim = sim
                    best_id = f"SV_Cau{prev_num}"

        if best_sim >= 0.80:
            removed.append((item["source_num"], item["chapter"], best_id, best_sim, item["question"][:90]))
        else:
            seen_sv.append((item["source_num"], nq, lnq))
            kept.append(item)

    print(f"\nSo cau bi loai do trung Lop 1 (>= 0.80): {len(removed)}")
    for r in removed[:20]:
        print(f"  [DUP] Cau {r[0]} (Ch{r[1]}) ~ {r[2]} ({r[3]:.2f}): {r[4]}")
    if len(removed) > 20:
        print(f"  ... va {len(removed) - 20} cau trung khac.")

    print(f"\nSo cau con lai (ung vien chua trung): {len(kept)}")
    by_ch = {}
    for item in kept:
        by_ch[item["chapter"]] = by_ch.get(item["chapter"], 0) + 1
    for ch in sorted(by_ch):
        print(f"  Chuong {ch}: {by_ch[ch]} cau")

    out_dir = os.path.join("data", "temp_sach_vang")
    os.makedirs(out_dir, exist_ok=True)
    for old_f in glob.glob(os.path.join(out_dir, "sv_batch_*.json")):
        os.remove(old_f)

    batch_size = 40
    created_files = []
    for i in range(0, len(kept), batch_size):
        batch_idx = i // batch_size + 1
        batch = kept[i : i + batch_size]
        out_path = os.path.join(out_dir, f"sv_batch_{batch_idx:02d}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(batch, f, ensure_ascii=False, indent=2)
        created_files.append((out_path, len(batch)))

    print(f"\nDa tao {len(created_files)} file batch trong {out_dir}:")
    for p, cnt in created_files:
        print(f"  - {p} ({cnt} cau)")


if __name__ == "__main__":
    main()
