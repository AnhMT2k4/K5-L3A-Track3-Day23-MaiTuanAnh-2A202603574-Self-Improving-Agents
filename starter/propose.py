import json
from pathlib import Path
import shutil

from harness.contracts import atomic_text

# Cho sẵn trong harness/proposals.py: schema Proposal, bộ đọc JSON nghiêm ngặt và
# hàm ghi diff cùng metadata. Nên đọc trước khi viết hai hàm bên dưới.
from harness.proposals import Proposal, parse_proposal, write_candidate_record


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    """Nhận các cụm dev và snapshot v0, trả messages chứa role và content.

    Message cuối có content là chuỗi JSON với 3 khóa split ("dev"), cards và
    config. Card lấy từ các cụm đầu danh sách theo đúng thứ tự nhận vào, tối
    đa min(3, max_cards) và không âm. Mỗi card có key, count (len task_ids) và
    events tóm tắt từ dev (chỉ giữ suite, passed, attempt, failed_tags).
    config ánh xạ đường dẫn tương đối (system_prompt.md, skills/*.md,
    memory.jsonl) sang nội dung của snapshot. Không gửi nội dung test hoặc
    metadata riêng của evaluator. Từ chối cụm ngoài dev
    bằng ValueError. Ví dụ 5 cụm dev với max_cards=9 cho tối đa 3 card.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    if max_cards < 0:
        raise ValueError("max_cards không được âm")

    for cluster in clusters:
        if not isinstance(cluster, dict) or cluster.get("split") != "dev":
            raise ValueError("Chỉ chấp nhận cụm từ split='dev'")

    config_dir = Path(config_dir)
    config: dict[str, str] = {}
    for rel in ("system_prompt.md", "memory.jsonl"):
        p = config_dir / rel
        if p.is_file():
            config[rel] = p.read_text(encoding="utf-8")
    skills_dir = config_dir / "skills"
    if skills_dir.is_dir():
        for skill in sorted(skills_dir.glob("*.md")):
            if skill.is_file():
                config[f"skills/{skill.name}"] = skill.read_text(encoding="utf-8")

    limit = min(3, max_cards)
    cards: list[dict] = []
    for cluster in clusters[:limit]:
        events: list[dict] = []
        for item in cluster.get("evidence", []):
            if not isinstance(item, dict):
                continue
            if item.get("split", "dev") != "dev":
                raise ValueError("Chỉ chấp nhận evidence từ split='dev'")
            ev = item.get("event") if isinstance(item.get("event"), dict) else item
            summary = {k: ev[k] for k in ("suite", "passed", "attempt", "failed_tags") if k in ev}
            if summary:
                events.append(summary)
        cards.append({
            "key": cluster["key"],
            "count": len(cluster.get("task_ids", [])),
            "events": events,
        })

    payload = {"split": "dev", "cards": cards, "config": config}
    return [
        {"role": "system", "content": "Analyze dev failure clusters and propose a single mutable config change as JSON."},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    """Áp Proposal lên bản sao snapshot base_dir và trả đường dẫn out_dir.

    Tạo đúng 1 thay đổi cấu hình, rồi gọi write_candidate_record(out_dir,
    proposal, before, after) với nội dung trước và sau của target_file để ghi
    diff cạnh out_dir và results/candidate.json. edit_prompt và add_skill thay
    hoặc tạo cả tệp, add_memory nối vào cuối memory.jsonl. Không sửa
    state.json: checksum memory do bước release tính lại, sửa ở đây sẽ thành
    tệp đổi thứ hai và bị guard từ chối. Giữ nguyên các tệp khác. Từ chối ghi đè thư mục
    ứng viên, skill trùng và thay đổi rỗng bằng ValueError. Lỗi đọc hoặc ghi
    có thể gây OSError. Ví dụ nối 3 dòng memory chỉ đổi 1 tệp và sinh 1 diff.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    base_dir = Path(base_dir)
    out_dir = Path(out_dir)
    if out_dir.exists():
        raise ValueError(f"Thư mục ứng viên đã tồn tại: {out_dir}")

    rel_parts = Path(proposal.target_file).parts
    if ".." in rel_parts:
        raise ValueError("Đường dẫn target_file không hợp lệ")

    shutil.copytree(base_dir, out_dir, ignore=shutil.ignore_patterns("__pycache__"))
    target = out_dir / proposal.target_file
    if not target.resolve().is_relative_to(out_dir.resolve()):
        shutil.rmtree(out_dir, ignore_errors=True)
        raise ValueError("Đường dẫn target_file vượt ra ngoài thư mục ứng viên")

    kind = proposal.change_type
    if kind == "edit_prompt":
        before = target.read_text(encoding="utf-8") if target.is_file() else ""
        after = proposal.content
        if after.replace("\r\n", "\n") == before.replace("\r\n", "\n"):
            shutil.rmtree(out_dir, ignore_errors=True)
            raise ValueError("Thay đổi prompt rỗng")
    elif kind == "add_skill":
        if target.exists():
            shutil.rmtree(out_dir, ignore_errors=True)
            raise ValueError(f"Skill đã tồn tại: {proposal.target_file}")
        before = ""
        after = proposal.content
        if not after.strip():
            shutil.rmtree(out_dir, ignore_errors=True)
            raise ValueError("Nội dung skill rỗng")
    elif kind == "add_memory":
        before = target.read_text(encoding="utf-8") if target.is_file() else ""
        addition = proposal.content.strip()
        if not addition:
            shutil.rmtree(out_dir, ignore_errors=True)
            raise ValueError("Nội dung memory rỗng")
        sep = "" if (not before or before.endswith("\n")) else "\n"
        after = before + sep + addition + "\n"
        if after.replace("\r\n", "\n") == before.replace("\r\n", "\n"):
            shutil.rmtree(out_dir, ignore_errors=True)
            raise ValueError("Thay đổi memory rỗng")
    else:
        shutil.rmtree(out_dir, ignore_errors=True)
        raise ValueError(f"change_type không hỗ trợ: {kind}")

    atomic_text(target, after)
    write_candidate_record(out_dir, proposal, before, after)
    return out_dir
