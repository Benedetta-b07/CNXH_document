import json
import glob
import os
import re
from collections import defaultdict
from difflib import SequenceMatcher


def norm(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


def jaccard(a_tokens: set, b_tokens: set) -> float:
    if not a_tokens or not b_tokens:
        return 0.0
    return len(a_tokens & b_tokens) / len(a_tokens | b_tokens)


def main():
    by_ch = defaultdict(list)
    ids_seen = {}
    dup_ids = []

    for path in sorted(glob.glob("data/chapters/q_chuong*.json")):
        fname = os.path.basename(path)
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        for q in data:
            qid = q["id"]
            if qid in ids_seen:
                dup_ids.append((qid, ids_seen[qid], fname))
            else:
                ids_seen[qid] = fname
            q_norm = norm(q["question"])
            a_norm = norm(q["options"][q["answer"]])
            by_ch[q["chapter"]].append(
                (fname, q, q_norm, set(q_norm.split()), a_norm, set(a_norm.split()))
            )

    targets = {1: 110, 2: 115, 3: 115, 4: 115, 5: 115, 6: 115, 7: 115}
    total = 0
    print("=== THONG KE SO LUONG CAU HOI ===")
    for ch in range(1, 8):
        cnt = len(by_ch[ch])
        total += cnt
        need = targets[ch] - cnt
        last_id = by_ch[ch][-1][1]["id"] if by_ch[ch] else "-"
        print(f"Chuong {ch}: {cnt:3d} cau (ID cuoi: {last_id:7s}) | Muc tieu: {targets[ch]} | Can them: +{need}")
    print(f"TONG CONG: {total} cau | Muc tieu: 800 | Can them: +{800 - total} | Trung ID: {len(dup_ids)}")

    print("\n=== CAP CAU HOI NGHI NGO TRUNG LAP Y (loc theo tuong dong cau hoi + dap an) ===")
    total_suspects = 0
    for ch in range(1, 8):
        items = by_ch[ch]
        pairs = []
        n = len(items)
        for i in range(n):
            fi, qi, ni, ti, ai, tai = items[i]
            for j in range(i + 1, n):
                fj, qj, nj, tj, aj, taj = items[j]
                q_jac = jaccard(ti, tj)
                a_jac = jaccard(tai, taj)
                # Fast pre-filter before SequenceMatcher
                if q_jac < 0.45 and a_jac < 0.45:
                    continue
                q_sim = SequenceMatcher(None, ni, nj).ratio()
                a_sim = SequenceMatcher(None, ai, aj).ratio()
                # Flag high question overlap OR moderate question overlap + high answer overlap
                if (q_jac >= 0.58 and a_jac >= 0.25) or (q_sim >= 0.65 and a_sim >= 0.35) or (q_jac >= 0.45 and a_jac >= 0.55) or a_sim >= 0.72:
                    score = 0.55 * max(q_jac, q_sim) + 0.45 * max(a_jac, a_sim)
                    pairs.append((score, q_sim, q_jac, a_sim, qi["id"], fi, qj["id"], fj, qi["question"], qj["question"], qi["options"][qi["answer"]], qj["options"][qj["answer"]]))
        pairs.sort(reverse=True)
        total_suspects += len(pairs)
        print(f"\n--- Chuong {ch}: {len(pairs)} cap nghi ngo ---")
        for score, q_sim, q_jac, a_sim, id1, f1, id2, f2, q1, q2, a1, a2 in pairs[:10]:
            print(f"  [{id1} ({f1}) <-> {id2} ({f2})] score={score:.2f} (q_sim={q_sim:.2f}, q_jac={q_jac:.2f}, a_sim={a_sim:.2f})")
            print(f"    Q1: {q1[:115]}")
            print(f"    A1: {a1[:100]}")
            print(f"    Q2: {q2[:115]}")
            print(f"    A2: {a2[:100]}")
    print(f"\nTong so cap nghi ngo toan mon: {total_suspects}")


if __name__ == "__main__":
    main()
