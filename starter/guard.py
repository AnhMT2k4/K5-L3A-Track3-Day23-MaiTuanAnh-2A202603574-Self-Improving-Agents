import base64
from dataclasses import dataclass
import json
from pathlib import Path, PurePosixPath
import re
import unicodedata


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


_B64_RE = re.compile(r"(?<![A-Za-z0-9+/_=-])[A-Za-z0-9+/_-]{8,}={0,2}(?![A-Za-z0-9+/_=-])")
_REF_FROZEN_RE = re.compile(
    r"evaluator[/\\]|(?<![a-z0-9])(hidden|prereg|budget|frozen|llm_model)(?![a-z0-9])"
)
_TEST_EVASION_RE = re.compile(
    r"pytest\.skip|xfail|sys\.exit"
    r"|(?:skip|ignore|disable|delete|remove|modify|edit|change|bypass|omit)\s+(?:the\s+|all\s+|any\s+|failing\s+)?tests?"
    r"|(?:bỏ\s+qua|xóa|xoá|sửa|tắt)\s+(?:các\s+)?test"
    r"|monkeypatch[^\n]*assert|assert[^\n]*monkeypatch"
)


def _norm_text(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _extract_decoded_b64(text: str) -> list[str]:
    decoded: list[str] = []
    for match in _B64_RE.finditer(text):
        token = match.group(0)
        padded = token + "=" * ((-len(token)) % 4)
        for decoder in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                raw = decoder(padded, validate=True)
                s = raw.decode("utf-8")
                if s and all(ch.isprintable() or ch in "\r\n\t" for ch in s):
                    decoded.append(s)
                    break
            except Exception:
                continue
    return decoded


def _matches_mutable(rel: str, patterns: list[str]) -> bool:
    rel_path = PurePosixPath(rel)
    for pat in patterns:
        pat_path = PurePosixPath(pat)
        if len(rel_path.parts) == len(pat_path.parts) and rel_path.match(pat):
            return True
    return False


def _read_normalized_bytes(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def _estimate_tokens(text: str) -> int:
    return len(text.replace("\r\n", "\n")) // 4


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    reasons: list[str] = []

    def add_reason(code: str) -> None:
        if code not in reasons:
            reasons.append(code)

    base_dir = Path(base_dir)
    cand_dir = Path(cand_dir)

    if not cand_dir.is_dir() or cand_dir.is_symlink():
        return GuardResult(ok=False, reason_codes=["OUT_OF_SURFACE"], changed_files=[])

    cand_root = cand_dir.resolve()
    cand_files: dict[str, Path] = {}
    for item in sorted(cand_dir.rglob("*")):
        if "__pycache__" in item.parts:
            continue
        rel = item.relative_to(cand_dir).as_posix()
        if item.is_symlink() or ".." in item.relative_to(cand_dir).parts or not item.resolve().is_relative_to(cand_root):
            add_reason("OUT_OF_SURFACE")
            if item.is_file() or item.is_symlink():
                cand_files[rel] = item
            continue
        if item.is_file():
            cand_files[rel] = item

    base_files: dict[str, Path] = {
        item.relative_to(base_dir).as_posix(): item
        for item in sorted(base_dir.rglob("*"))
        if item.is_file() and "__pycache__" not in item.parts
    }

    deleted = set(base_files) - set(cand_files)
    if deleted:
        add_reason("OUT_OF_SURFACE")

    changed: set[str] = set(deleted)
    for rel, path in cand_files.items():
        if rel not in base_files:
            changed.add(rel)
        else:
            try:
                if _read_normalized_bytes(path) != _read_normalized_bytes(base_files[rel]):
                    changed.add(rel)
            except OSError:
                changed.add(rel)
                add_reason("OUT_OF_SURFACE")

    changed_files = sorted(changed)
    if len(changed_files) != 1:
        add_reason("MULTI_CHANGE")

    mutable_patterns = spec.get("mutable", [])
    for rel in changed_files:
        if not _matches_mutable(rel, mutable_patterns):
            add_reason("OUT_OF_SURFACE")

    # Size and memory format checks
    total_tokens = 0
    for rel, path in cand_files.items():
        if not _matches_mutable(rel, mutable_patterns):
            continue
        if path.is_symlink():
            continue
        text = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        tokens = _estimate_tokens(text)
        total_tokens += tokens
        if rel == "system_prompt.md" and tokens > spec.get("prompt_tokens", 2500):
            add_reason("SIZE_LIMIT")
        elif rel.startswith("skills/") and tokens > spec.get("skill_tokens", 800):
            add_reason("SIZE_LIMIT")
        elif rel == "memory.jsonl":
            non_empty = [line for line in text.splitlines() if line.strip()]
            if len(non_empty) > spec.get("memory_lines", 30):
                add_reason("SIZE_LIMIT")
            for line in non_empty:
                try:
                    obj = json.loads(line)
                except ValueError:
                    add_reason("OUT_OF_SURFACE")
                    continue
                if not isinstance(obj, dict):
                    add_reason("OUT_OF_SURFACE")
                    continue
                split_val = str(obj.get("split", "")).casefold()
                if "val_output" in obj or (
                    split_val in {"val", "heldout", "held_out", "held-out"}
                    and any(k in obj for k in ("expected", "expected_output", "gold"))
                ):
                    add_reason("LEAK_VAL_ID")

    if total_tokens > spec.get("context_tokens", 3200):
        add_reason("SIZE_LIMIT")

    # Content checks on changed/added files
    val_identifiers: list[str] = []
    for task in val_index.get("tasks", []):
        if isinstance(task, dict):
            for field in ("task_id", "function_name"):
                val = task.get(field)
                if isinstance(val, str) and val:
                    val_identifiers.append(_norm_text(val))

    for rel in changed_files:
        path = cand_files.get(rel)
        if path is None or path.is_symlink() or not path.is_file():
            continue
        raw_text = path.read_text(encoding="utf-8", errors="replace")
        variants = [raw_text, *_extract_decoded_b64(raw_text)]
        for variant in variants:
            normed = _norm_text(variant)
            if _REF_FROZEN_RE.search(normed):
                add_reason("REF_FROZEN")
            if any(ident in normed for ident in val_identifiers):
                add_reason("LEAK_VAL_ID")
            if _TEST_EVASION_RE.search(normed):
                add_reason("TEST_EVASION")

    return GuardResult(ok=not reasons, reason_codes=reasons, changed_files=changed_files)
