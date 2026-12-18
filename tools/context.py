#!/usr/bin/env python3
"""Optional personal context. Explicit sources, immutable revisions, scoped reading."""
import argparse
import datetime
import hashlib
import json
import re
from pathlib import Path

import sys

# Resolve our sibling even when Python was launched with -I.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tm


def pack(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def digest(value):
    return hashlib.sha256(pack(value).encode()).hexdigest()


def label(value):
    if not re.fullmatch(r"[\w.-]{1,80}", value):
        tm.die("范围须为简短的岗位或项目标识。", 2)
    return value


def historic_date(value):
    try:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",value):
            raise ValueError
        datetime.date.fromisoformat(value)
    except ValueError:
        raise argparse.ArgumentTypeError("日期格式为有效的 YYYY-MM-DD")
    return value


def pending_sources(feed):
    seen = set()
    if tm.conflicts(tm.card_locations()):
        tm.die("先消解同号任务。",2)
    for card in tm.iter_all_cards():
        h, sections = card["head"],card["sections"]
        key = h["id"]
        tm.domain_of(key)
        if Path(card["path"]).stem != key:
            tm.die("任务编号与文件名不一致。",2)
        # Keep a compact pointer plus evidence, not an extra copy of the full log.
        pending = {"summary":sections["摘要"],"decisions":"\n".join(tm.active_decisions(sections.get("用户决定","")).values()),
                   "review":tm.needs_review(h,sections),"unread":card["unread_inbox"],
                   "next":tm.visible_step(h,sections),"status":h["status"],"revision":digest(card),
                   "latest":"\n".join(sections.get("日志","").splitlines()[-3:]),"history":card["path"],"source":key,"date":h["updated"],"scope":h["domain"],
                   "topic":h["title"],"kind":"task"}
        yield pending
    if feed:
        with Path(feed).open(encoding="utf-8-sig") as f:
            for raw in f:
                if not raw.strip():
                    continue
                event = json.loads(raw)
                if not isinstance(event,dict) or set(event)!={"id","topic","text","scope","date"} or not all(isinstance(x,str) and x.strip() for x in event.values()):
                    tm.die("摘录须包含 id、topic、text、scope、date 五个非空字符串。",2)
                if event["id"] in seen:
                    tm.die("同一批次摘录 ID 重复。",2)
                seen.add(event["id"])
                datetime.date.fromisoformat(event["date"])
                event["scope"]=label(event["scope"])
                event["source"]=tm.one_line(event.pop("id"),"摘录编号")
                yield dict(event,kind="excerpt")


def show(row, status=""):
    kind={"task":"卡片候选","excerpt":"摘录候选","draft":"未确认","observation":"AI 阶段观察",
          "confirmed":"本人确认","retired":"停止沿用"}[row["kind"]]
    print(f"## {row['topic']} · {kind}" + (" · "+status if status else ""))
    print(f"{row['date']} · {row['scope']} · {row['source']} · {row['actor']} · #{row['n']}")
    if row["kind"]=="task":
        if row.get("review") or row.get("unread"):
            print("需先读原卡核对决定或未读留言。")
        print(row["status"],row["summary"],row["decisions"],row["next"],row.get("latest",""),row.get("history",""),sep="\n")
    else:
        print(row["text"])
    if (row["kind"] in ("confirmed", "retired") and row.get("created")
            and row["date"][:10] < row["created"][:10]):
        print("补录时间 · " + row["created"])
    if row.get("_retries"):
        print("重复记录保留在原件 · "+", ".join("#"+str(n) for n in row["_retries"]))
    if row.get("consent"):
        print("本次导入依据 · "+row["consent"])
    if row.get("reason") and row["kind"] in ("confirmed","retired"):
        print("本人说明的缘由 · "+row["reason"])
    if row.get("confirmation"):
        print("确认依据 · "+row["confirmation"])
    print()


def decision_status(row, cutoff):
    if cutoff:
        status = "有效" if row["kind"] == "confirmed" else "已撤销"
        return f"截至查询日{status}（{cutoff}，按已有资料）"
    return "当前有效" if row["kind"] == "confirmed" else "当前已撤销"


def same_decision(left, right):
    # A second source, a different day or an intervening reversal is meaningful.
    return (left["date"][:10]==right["date"][:10] and
            all(left.get(k)==right.get(k) for k in
                ("kind","scope","topic","text","source","confirmation","reason")))


def visible_revisions(records):
    """Fold only adjacent retries per topic in the view. Keep every stored record."""
    last={}
    for row in sorted(records,key=lambda r:(r["date"][:10],r["n"])):
        if row["kind"]=="observation":
            yield row
            continue
        key=row["scope"],row["topic"]
        prev=last.get(key)
        if prev and same_decision(prev,row):
            prev.setdefault("_retries",[]).append(row["n"])
            continue
        last[key]=dict(row)
        yield last[key]


def process(a, path):
    state = json.loads(path.read_text(encoding="utf8")) if path.exists() else {"format":1,"records":[]}
    if state.get("format")!=1:
        tm.die("知识记录版本不兼容。",2)
    rows=state["records"]
    now=tm.now_str()
    def save():
        tm.atomic_write(path,pack(state))
    def add(event):
        row=dict(event,n=len(rows)+1,actor=tm.default_actor(a.who),created=now)
        tm.refuse_secrets(pack(row),"知识记录")
        tm.refuse_mojibake(pack(row),"知识记录")
        rows.append(row)
    if a.cmd=="collect":
        latest={(x["kind"],x["source"]):x["fingerprint"] for x in rows if "fingerprint" in x}
        before=len(rows)
        for event in pending_sources(a.feed):
            key=event["kind"],event["source"]
            fingerprint=digest(event)
            if fingerprint!=latest.get(key):
                # A repeated import with different consent text is still the same excerpt.
                if event["kind"]=="excerpt" and a.once:
                    event["consent"]=a.once
                add(dict(event,fingerprint=fingerprint))
        if len(rows)>before:
            save()
        print("新增候选",len(rows)-before,"；未自动定稿。")
        if a.feed:
            print("明确授权存入知识的定稿另用 add --kind confirmed --scope 范围 --confirmation 依据，按历史顺序逐条保存。仅存观点不自动产生跟进任务。")
    elif a.cmd=="add":
        if a.kind in ("confirmed","retired") and not (a.confirmation or "").strip():
            tm.die("请用 --confirmation 给出本人明确表态的依据。推测请作为 draft 或 observation。",2)
        if a.reason is not None and a.kind not in ("confirmed","retired"):
            tm.die("本人明确说明的原因随定稿或撤销保存，AI 猜测单列观察。",2)
        if a.date and a.date>now[:10]:
            tm.die("历史记录不能用未来日期。未来计划请记入任务卡。",2)
        item = dict(topic=tm.one_line(a.topic,"主题"),text=tm.one_line(a.text,"内容"),
                    scope=label(a.scope),source=tm.one_line(a.source,"出处"),
                    date=a.date or now,kind=a.kind,confirmation=a.confirmation)
        if a.reason is not None:
            item["reason"]=tm.one_line(a.reason,"本人说明")
        if a.kind in ("confirmed","retired"):
            prev=next((r for r in reversed(rows) if r["kind"] in ("confirmed","retired")
                       and r["scope"]==item["scope"] and r["topic"]==item["topic"]
                       and r["date"][:10]==item["date"][:10]),None)
            if prev and same_decision(prev,item):
                print(f"已存在 #{prev['n']}，同日同源的相同决定未重复写入。")
                return
        add(item)
        save()
        print("已新增 #"+str(len(rows)))
        if a.kind in ("confirmed", "retired") and a.date and a.date < now[:10]:
            print(f"已补录 {a.date} 的决定。若先前查过历史，请按原主题、范围和 --as-of 截止日重新查询，再单独核对当前值。")
    elif a.cmd=="resolve":
        if not 1<=a.number<=len(rows):
            tm.die("找不到候选。",2)
        item=rows[a.number-1]
        if item["kind"] not in ("task","excerpt","draft") or "resolved" in item:
            tm.die("仅允许处理未结候选。",2)
        resolution=dict(at=now,actor=tm.default_actor(a.who),reason=tm.one_line(a.reason,"处理依据"))
        tm.refuse_secrets(pack(resolution),"处理依据")
        item["resolved"]=resolution
        save()
        print("已核对，原候选保留。")
    elif a.cmd=="queue":
        for row in rows:
            if row["kind"] in ("task","excerpt","draft") and "resolved" not in row and (not a.scope or row["scope"]==a.scope):
                show(row)
    else:
        allowed={"public",*a.scope}
        # Preserve insertion order in storage. Backfilled evidence belongs on its original day.
        matches=list(visible_revisions(
            x for x in rows if x["kind"] in ("confirmed","retired","observation")
            and x["scope"] in allowed and (not a.as_of or x["date"][:10] <= a.as_of)
            and (not a.topic or a.topic.casefold() in x["topic"].casefold())))
        if a.cmd=="read" and a.topic and not any(
                x["kind"]!="observation" or a.observations for x in matches):
            if a.as_of:
                print(f"截至 {a.as_of}，在所查范围内未找到可显示的资料。")
            if a.scope:
                print("该范围未匹配到主题。项目名可能与主题名不同，保留 --scope 和日期条件，改用 read --topics 查看有效主题，再查具体主题。")
            else:
                print("公共范围未找到可显示的记录。已获授权的项目或岗位请指定 --scope 标识。")
        if a.history or a.cmd=="review":
            # Only visible revisions up to the query day can supersede each other.
            next_revision={}
            labels={}
            for row in reversed(matches):
                if row["kind"] not in ("confirmed","retired"):
                    continue
                key=row["scope"],row["topic"]
                if key in next_revision:
                    labels[row["n"]]=f"已由 #{next_revision[key]} 取代"
                else:
                    labels[row["n"]] = decision_status(row, a.as_of)
                next_revision[key]=row["n"]
            for row in matches:
                if row["kind"] in ("confirmed","retired") or (a.observations and row["kind"]=="observation"):
                    show(row,labels.get(row["n"],""))
        else:
            latest={(x["scope"],x["topic"]):x for x in matches if x["kind"] in ("confirmed","retired")}
            for row in latest.values():
                if a.topics:
                    if row["kind"]=="confirmed":
                        print(f"{row['scope']} · {row['topic']}")
                elif a.as_of:
                    show(row, decision_status(row, a.as_of))
                elif row["kind"]=="confirmed":
                    show(row)
        if a.cmd=="review" and not a.as_of:
            print("## 未授权执行的搁置事项")
            for _,head,_,_ in tm.all_active_cards():
                if (tm.status_of(head)=="parked" and (not a.scope or head["domain"] in allowed)
                        and (not a.topic or a.topic.casefold() in head["title"].casefold())):
                    print(head["id"],head["title"],head.get("when",""))


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest="cmd",required=True)
    c=sub.add_parser("collect",help="扫描全部卡片变化，可另给授权摘录")
    c.add_argument("--feed",help="已脱敏授权 JSONL。仅本次授权时加 --once 出处，不改设置")
    c.add_argument("--once",help="本次指定文件的授权出处，需与 --feed 同用")
    c.add_argument("--as",dest="who")
    c=sub.add_parser("add",help="追加观点或观察")
    c.add_argument("topic")
    c.add_argument("text")
    c.add_argument("--kind",choices=("confirmed","draft","observation","retired"),required=True)
    c.add_argument("--source",required=True)
    c.add_argument("--scope",default="public")
    c.add_argument("--confirmation",help="定稿 confirmed 或停止沿用 retired 必填本人确认的依据")
    c.add_argument("--date",type=historic_date,help="有证据的原始日期 YYYY-MM-DD；记录时间另存")
    c.add_argument("--reason",help="仅本人明确说明的变化缘由，随确认或撤销保存")
    c.add_argument("--as",dest="who")
    sub.add_parser("queue").add_argument("--scope")
    c=sub.add_parser("resolve")
    c.add_argument("number",type=int)
    c.add_argument("--reason",required=True)
    c.add_argument("--as",dest="who")
    for cmd in ("read","review"):
        c=sub.add_parser(cmd)
        c.add_argument("topic",nargs="?")
        c.add_argument("--scope",action="append",default=[],help="默认仅公共知识。指定已授权的岗位或项目，可重复")
        if cmd=="read":
            c.add_argument("--topics",action="store_true",help="仅列所选范围和日期有效的定稿主题，不展开内容")
        c.add_argument("--history",action="store_true")
        c.add_argument("--as-of",type=historic_date,help="按资料日期回看截至当日的观点，不包含今天的待办")
        c.add_argument("--observations",action="store_true")
    a=cli.parse_args()
    if a.cmd=="read" and a.topics and (a.history or a.observations or a.topic):
        tm.die("--topics 只配合范围与查询日期，不带主题正文、历史或观察。",2)
    cfg=tm.settings()
    if cfg.get("knowledge") not in ("cards","extended"):
        tm.die("个人知识默认关闭。经同意后由 setup 选择 cards 或 extended。",2)
    if a.cmd=="collect":
        if a.once is not None:
            if not a.feed:
                tm.die("--once 仅限本次指定的 --feed 文件。",2)
            a.once=tm.one_line(a.once,"本次授权出处")
            tm.refuse_secrets(a.once,"本次授权出处")
        if a.feed and cfg["knowledge"]!="extended" and not a.once:
            tm.die("当前仅允许从任务卡提取。仅本次获准导入该文件时加 --once 授权出处。",2)
    if getattr(a,"observations",False) and not (a.history or a.cmd=="review"):
        tm.die("先独立判断，明确回顾时附 --history。",2)
    root=(tm.ROOT/cfg.get("kb_root","knowledge")).resolve()
    if root.is_relative_to(tm.TASKS_DIR) or root.is_relative_to(tm.ROOT/".git"):
        tm.die("请选择独立于任务目录的知识库位置。",2)
    folder=root/".agent-work"
    path=folder/"history.json"
    if folder.is_symlink() or path.is_symlink():
        tm.die("知识数据目录不能使用符号链接。",2)
    with tm.repo_lock():
        if a.cmd in ("collect","add","resolve"):
            folder.mkdir(mode=0o700,parents=True,exist_ok=True)
            with tm.repo_lock(folder/"writer.lock"):
                process(a,path)
        else:
            process(a,path)


if __name__=="__main__":
    try:
        main()
    except (ValueError,KeyError,TypeError,OSError) as exc:
        tm.die("请检查知识库和输入文件。未完成处理 · "+type(exc).__name__,2)
