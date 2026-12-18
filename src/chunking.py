from pathlib import Path

from src.rules import DATA_DIR

POLICY_DIR = DATA_DIR / "policies"


def _read_text(path):
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-16"):     # utf-16: PowerShell '>' se bani file ho to bhi padh lo
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"{path.name}: encoding samajh nahi aayi")


def split_policy(path):
    """Ek policy file -> (title, [(section_header, body), ...]). Split sirf '## ' heading pe hota hai;
    '### ' jaise chhote headings apne section ke andar hi rehte hain."""
    title = path.stem                       # '# ' wali line na mile to file ka naam
    sections = [["Intro", []]]              # title ke baad, pehle '## ' se pehle ka text
    for line in _read_text(path).splitlines():
        if line.startswith("## "):
            sections.append([line[3:].strip(), []])
        elif line.startswith("# "):
            title = line[2:].strip()
        else:
            sections[-1][1].append(line)
    out = []
    for header, body_lines in sections:
        body = "\n".join(body_lines).strip()
        if body:                            # khaali section ka chunk nahi banta
            out.append((header, body))
    return title, out


def load_policy_chunks(policy_dir=POLICY_DIR):
    """Har chunk: id, text (policy naam + section + asli wording), metadata."""
    chunks = []
    for path in sorted(Path(policy_dir).glob("*.md")):
        title, sections = split_policy(path)
        for n, (header, body) in enumerate(sections, start=1):
            chunks.append({
                "id": f"{path.stem}::{n}",
                "text": f"Policy: {title} | Section: {header}\n{body}",
                "metadata": {"policy": title, "section": header, "file": path.name},
            })
    return chunks