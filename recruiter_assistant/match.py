"""Candidates के दिए resume का requirement से मिलान। सिर्फ़ skills देखी जाती हैं।
चलाएँ: python match.py  (requirement.txt में skills comma से, resumes/ folder में .txt files)"""
import glob, os, re


def rank(requirement, resumes):
    skills = [s.strip().lower() for s in requirement.split(",") if s.strip()]
    result = []
    for name, text in resumes.items():
        low = text.lower()
        have = [s for s in skills if re.search(r"(?<!\w)" + re.escape(s) + r"(?!\w)", low)]
        missing = [s for s in skills if s not in have]
        score = round(100 * len(have) / len(skills)) if skills else 0
        result.append((score, name, have, missing))
    return sorted(result, key=lambda r: (-r[0], r[1]))


if __name__ == "__main__":
    with open("requirement.txt", encoding="utf-8") as f:
        need = f.read()
    docs = {}
    for path in glob.glob("resumes/*.txt"):
        with open(path, encoding="utf-8") as f:
            docs[os.path.basename(path)] = f.read()
    for score, name, have, missing in rank(need, docs):
        print(f"{score}%  {name}\n   है: {', '.join(have) or '-'}\n   नहीं: {', '.join(missing) or '-'}")
