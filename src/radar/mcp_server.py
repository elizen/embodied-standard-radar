"""Pure Python 3 Stdlib Model Context Protocol (MCP) Server for Embodied AI & Standard Radar."""
from __future__ import annotations; from collections import Counter; import io, json, re, sys; from pathlib import Path; from typing import Any, BinaryIO, Sequence
from .exporter import (_pick_single_free_special_index, _prepare_public_items, _read_json_optional,
                       _sanitize_digest_for_public_artifact, _sort_date_key, build_llms_txt_content)
from .framework import VALID_CHAIN_IDS, build_framework_payload, query_framework_matrix, query_market_ledgers; from .models import now_iso; from .pipeline import PROJECT_ROOT
from .research import load_theses
from .taxonomy import (COMPLIANCE_MARKETS, COMPLIANCE_MORPHOLOGIES, COMPLIANCE_SUBSYSTEMS, SUBCATEGORY_DEFS,
                       build_taxonomy_payload, classify_standard_subcategory, evaluate_compliance,
                       extract_deadline_info, is_mandatory_standard, is_tracked_standard, parse_ref_datetime)
Obj = dict[str, Any]; MCP_PROTOCOL_VERSION, MAX_FRAME_BYTES = "2024-11-05", 16 * 1024 * 1024
_SUBCAT_MAP, _TYPES = {s["code"]: s for s in SUBCATEGORY_DEFS}, {"s": "string", "i": "integer", "b": "boolean", "a": "array"}
def load_theses_from_dir(data_dir: Path, library_dir: Path | None, default_updated: str = "") -> tuple[str, list[Obj]]:
    for fn, req_nonempty in (("theses.json", bool(default_updated)), ("digests.json", True)):
        doc = _read_json_optional(data_dir / fn)
        if isinstance(th := doc.get("theses"), list) and (th or not req_nonempty):
            return str(doc.get("updated_at") or doc.get("generated_at") or default_updated), [t for t in th if isinstance(t, dict)]
    lib = load_theses(library_dir=library_dir)
    return str(lib.get("updated_at") or default_updated), [t for t in (lib.get("theses") or []) if isinstance(t, dict)]
def filter_theses(theses: Sequence[Obj], *, lens: str = "", category: str = "", query: str = "") -> list[Obj]:
    lq, cq, qq = lens.strip().lower(), category.strip().lower(), query.strip().lower()
    l_ok = lambda t: (not lq or lq in ("all", "全部") or lq in (str(t.get("lens") or "").lower(), str(t.get("chain_id") or "").lower())
                      or lq in str(t.get("lens_label") or "").lower())
    return [t for t in theses if isinstance(t, dict) and l_ok(t) and (not cq or cq in ("all", "全部") or cq in str(t.get("category") or "").lower())
            and (not qq or qq in json.dumps(t, ensure_ascii=False).lower())]
def _chk_int(val: Any, name: str, lo: int = 1, cap: int | None = None) -> int:
    if not isinstance(val, int) or isinstance(val, bool) or val < lo:
        raise ValueError(f"{name} must be an integer >= {lo}")
    return min(val, cap) if cap is not None else val
def _rpc_err(rid: Any, code: int, msg: str) -> Obj:
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": msg}}
def _tool(name: str, desc: str, specs: Sequence[str], req: Sequence[str] = ()) -> Obj:
    props: Obj = {}
    for sp in specs:
        pn, pt_c, pd, *rest = sp.split(":", 3); pt, ex = _TYPES[pt_c], (rest[0] if rest else ""); p: Obj = {"type": pt, "description": pd}
        if pt == "integer" and ".." in ex:
            p["minimum"], p["maximum"] = (int(x) for x in ex.split("..", 1))
        elif ex:
            p["items" if pt == "array" else "enum"] = {"type": "string", "enum": ex.split("|")} if pt == "array" else ex.split("|")
        props[pn] = p
    return {"name": name, "description": desc, "inputSchema": {"type": "object", "properties": props, **({"required": list(req)} if req else {})}}
_M_IDS, _K_IDS, _S_IDS = ("|".join(x["id"] for x in g) for g in (COMPLIANCE_MORPHOLOGIES, COMPLIANCE_MARKETS, COMPLIANCE_SUBSYSTEMS)); TOOL_DEFINITIONS: tuple[Obj, ...] = (
    _tool("radar_search", "检索五赛道公开动态、标准号与计划号。",
          ("query:s:关键词", "track:s:赛道:all|committee|standard|policy|industry|tech", "relevance:s:相关度:all|core|related", "status:s:状态", "limit:i:上限:1..50")),
    _tool("radar_deadlines", "查询处于公示或征求意见期的标准倒计时清单。", ("max_days:i:剩余天数上限:0..365", "limit:i:返回上限:1..50")),
    _tool("radar_standard_detail", "按标准号、计划号、ID 或标题查询标准详情及 50 子门类映射。", ("identifier:s:标准号或关键词",), ("identifier",)),
    _tool("radar_compliance_check", "按本体构型、目标市场和子系统生成产品合规对标清单。", (f"morphology:s:构型:{_M_IDS}", f"market:s:市场:{_K_IDS}", f"subsystems:a:子系统:{_S_IDS}")),
    _tool("radar_taxonomy_matrix", "查询 2026 版国家标准体系 6 大板块与 50 子门类覆盖度、强标与空白区。", ("pillar:s:板块:A|B|C|D|E|F", "only_whitespace:b:仅空白区", "only_mandatory:b:仅含强标")),
    _tool("radar_coalition_org", "查询标委会或起草单位参与的全部公开标准明细与阶段统计。", ("org:s:标委会或单位关键词", "limit:i:上限:1..50")),
    _tool("radar_theses", "查询长期技术与商业路线分歧台账，支持按分析维度筛选。", ("lens:s:分析维度", "category:s:类别", "query:s:关键词")),
    _tool("radar_latest_digest", "读取公开深度专题、周报或月报试读导读。", ("period:s:类型:special|weekly|monthly", "key:s:期号")),
    _tool("radar_framework_diagnose", "按四个分析维度评估细分方向进度，查询拆解案例与政策解读。", ("diagnosis:s:进度状态", f"chain:s:分析维度:{'|'.join(VALID_CHAIN_IDS)}", "query:s:关键词")),
    _tool("radar_market_ledger", "查询整机厂商出货核实台账、市场资金流向与大模型能力边界。", ("section:s:分区:all|shipments|funding|agi", "query:s:关键词")),
); RESOURCE_DEFINITIONS: tuple[dict[str, str], ...] = tuple({"uri": u, "name": n, "description": d, "mimeType": m} for u, n, d, m in (
    ("radar://framework/4d-essence", "具身智能行业判断与出货融资核实台账", "四个分析维度、细分方向评估表与出货/投融资台账 JSON。", "application/json"),
    ("radar://llms/overview", "具身智能与标准动态雷达全景索引", "雷达全景统计、公示窗口、核心辩题与免费专题索引。", "text/markdown"),
    ("radar://taxonomy/2026-guidelines", "国家人形机器人标准体系 50 子门类矩阵", "工信部联科〔2026〕285号 6 大板块与 50 子门类映射 JSON。", "application/json"),
    ("radar://theses/all", "具身智能长期路线分歧与正反实证台账", "核心辩题、正反实证、关联标准与观察指标 JSON。", "application/json"),
)); _KNOWN_TOOLS = {t["name"] for t in TOOL_DEFINITIONS}
def _it_base(it: Obj, code_fb: str = "标准") -> Obj:
    return {"id": it.get("id") or it.get("project_key"), "title": it.get("title") or "", "status": it.get("status") or "",
            "code": it.get("std_code") or it.get("plan_code") or (it.get("level") or code_fb if code_fb else ""),
            "org": it.get("org") or "", "drafting_orgs_count": it.get("drafting_orgs_count", 0), "url": it.get("url") or ""}
class RadarMcpServer:
    def __init__(self, data_dir: str | Path | None = None, *, library_dir: str | Path | None = None) -> None:
        self.data_dir = Path(data_dir) if data_dir else PROJECT_ROOT / "site/data"; self.library_dir = Path(library_dir) if library_dir else PROJECT_ROOT / "library"
    def _items(self) -> tuple[str, list[Obj]]:
        rd, md = _read_json_optional(self.data_dir / "radar.json"), _read_json_optional(self.data_dir / "meta.json")
        pub_raw = sorted(_prepare_public_items(rd.get("items") or [])[1], key=_sort_date_key, reverse=True)
        return str(rd.get("generated_at") or md.get("generated_at") or now_iso()), pub_raw
    def _tax(self) -> Obj:
        d = _read_json_optional(self.data_dir / "taxonomy.json")
        return d if (d.get("pillars") and d.get("compliance_profiles")) else build_taxonomy_payload(*self._items()[::-1], public_safe=True)
    def _fw(self) -> Obj:
        d = _read_json_optional(self.data_dir / "framework.json")
        return d if (d.get("chains") and d.get("market_ledgers")) else build_framework_payload((ti := self._items())[1], library_dir=self.library_dir, generated_at=ti[0])
    def _digests(self) -> dict[str, list[Obj]]:
        doc = _read_json_optional(self.data_dir / "digests.json"); raw = {k: [e for e in (doc.get(k) or []) if isinstance(e, dict)] for k in ("special", "weekly", "monthly")}
        fidx = _pick_single_free_special_index(raw["special"])
        cln = lambda e, free: {k: v for k, v in _sanitize_digest_for_public_artifact(e, full_text=(free and e.get("locked") is not True)).items() if k != "items"}
        return {"special": [cln(e, i == fidx) for i, e in enumerate(raw["special"])],
                "weekly": [cln(e, False) for e in raw["weekly"]], "monthly": [cln(e, False) for e in raw["monthly"]]}
    def _tool_radar_search(self, a: Obj) -> Obj:
        q, stf = str(a.get("query") or "").strip(), str(a.get("status") or "").strip()
        tr, rel, lim = str(a.get("track") or "all").strip().lower(), str(a.get("relevance") or "all").strip().lower(), _chk_int(a.get("limit", 15), "limit", 1, 50)
        if tr not in ("all", "committee", "standard", "policy", "industry", "tech") or rel not in ("all", "core", "related"):
            raise ValueError(f"Invalid track/relevance: {tr}/{rel}")
        ts, items = self._items(); toks, out = [t.lower() for t in q.split() if t.strip()], []
        for it in items:
            trs = it.get("tracks") or [it.get("track")]
            if (tr != "all" and tr not in trs and it.get("track") != tr) or (rel != "all" and str(it.get("relevance") or "") != rel) or (stf and stf not in str(it.get("status") or "")):
                continue
            hay = f"{' '.join(str(it.get(k) or '') for k in ('title', 'std_code', 'plan_code', 'org', 'source_name', 'summary'))} {' '.join(str(x) for x in (it.get('tags') or []))}".lower()
            if not toks or all(t in hay for t in toks):
                out.append({**_it_base(it, ""), "track": it.get("track"), "tracks": trs, "relevance": it.get("relevance"),
                            "org": it.get("org") or it.get("source_name") or "", "published_at": _sort_date_key(it),
                            "summary": str(it.get("summary") or "")[:240], "drafting_orgs_preview": it.get("drafting_orgs_preview", [])})
        return {"ok": True, "generated_at": ts, "query": {"query": q, "track": tr, "relevance": rel, "status": stf}, "total_matched": len(out), "items": out[:lim]}
    def _tool_radar_deadlines(self, a: Obj) -> Obj:
        md, lim, (ts, items) = _chk_int(a.get("max_days", 90), "max_days", 0), _chk_int(a.get("limit", 25), "limit", 1, 50), self._items(); rdt = parse_ref_datetime(ts)
        dls = sorted([{**_it_base(it), "deadline": ds, "days_left": dy, "is_mandatory": is_mandatory_standard(it),
                       "subcategory_code": (sub := classify_standard_subcategory(it) if is_tracked_standard(it) else ""),
                       "subcategory_name": _SUBCAT_MAP.get(sub, {}).get("name", "")}
                      for it in items for ds, dy in (extract_deadline_info(it, rdt),) if dy is not None and dy <= md],
                     key=lambda x: (x["days_left"], x["deadline"], str(x["title"])))
        return {"ok": True, "ref_date": ts[:10], "max_days": md, "count": len(dls), "deadlines": dls[:lim]}
    def _tool_radar_standard_detail(self, a: Obj) -> Obj:
        if not (ident := str(a.get("identifier") or a.get("code") or a.get("id") or a.get("query") or "").strip()):
            raise ValueError("identifier is required")
        (ts, items), low, cmp = self._items(), ident.lower(), re.sub(r"\s+", "", ident.lower())
        fn = next((it for it in items if any(c and (c.lower() == low or re.sub(r"\s+", "", c.lower()) == cmp)
                                             for c in (str(it.get(k) or "") for k in ("id", "project_key", "std_code", "plan_code")))), None)
        for pool in (() if fn else ([x for x in items if is_tracked_standard(x)], items)):
            if fn := next((it for it in pool if low in (h := " ".join(str(it.get(k) or "") for k in ("id", "std_code", "plan_code", "title", "summary")).lower())
                           or cmp in re.sub(r"\s+", "", h)), None):
                break
        if not fn:
            return {"ok": False, "identifier": ident, "error": f"未找到匹配的标准或动态记录: {ident}"}
        sub = classify_standard_subcategory(fn) if is_tracked_standard(fn) else ""; meta, (ds, dy) = _SUBCAT_MAP.get(sub, {}), extract_deadline_info(fn, parse_ref_datetime(ts))
        tmap = {"pillar_code": meta.get("pillar", ""), "subcategory_code": sub, "subcategory_name": meta.get("name", ""),
                "subcategory_desc": meta.get("desc", ""), "is_mandatory": is_mandatory_standard(fn)}
        return {"ok": True, "item": fn, "taxonomy_mapping": tmap, "deadline_info": {"deadline": ds, "days_left": dy, "is_open": dy is not None}}
    def _tool_radar_compliance_check(self, a: Obj) -> Obj:
        mp, mk, sb = str(a.get("morphology") or "biped_humanoid").strip(), str(a.get("market") or "cn").strip().lower(), a.get("subsystems")
        if mp not in {m["id"] for m in COMPLIANCE_MORPHOLOGIES} or mk not in {m["id"] for m in COMPLIANCE_MARKETS}:
            raise ValueError(f"Invalid morphology/market: {mp}/{mk}")
        if sb is not None and not isinstance(sb, (str, list)):
            raise ValueError("subsystems must be list or string")
        sl = None if sb is None else [s for x in (sb.split(",") if isinstance(sb, str) else sb) if (s := str(x).strip())]
        if sl and any(s not in {x["id"] for x in COMPLIANCE_SUBSYSTEMS} for s in sl):
            raise ValueError(f"Invalid subsystems: {sl}")
        return evaluate_compliance(self._tax(), morphology=mp, market=mk, subsystems=sl)
    def _tool_radar_taxonomy_matrix(self, a: Obj) -> Obj:
        pil, ows, om = str(a.get("pillar") or "").strip().upper(), bool(a.get("only_whitespace", False)), bool(a.get("only_mandatory", False))
        if pil and pil not in ("A", "B", "C", "D", "E", "F"):
            raise ValueError(f"Invalid pillar '{pil}'")
        tx = self._tax()
        pls = [{**p, "subcategories": [s for s in (p.get("subcategories") or []) if (not ows or s.get("is_whitespace")) and (not om or int(s.get("mandatory_count") or 0) > 0)]}
               for p in (tx.get("pillars") or []) if not pil or p.get("code") == pil]
        return {"ok": True, "guideline_ref": tx.get("guideline_ref"), "generated_at": tx.get("generated_at"), "summary": tx.get("summary"), "pillars": pls}
    def _tool_radar_coalition_org(self, a: Obj) -> Obj:
        oq, lim, (ts, items) = str(a.get("org") or "").strip(), _chk_int(a.get("limit", 20), "limit", 1, 50), self._items(); stds = [it for it in items if is_tracked_standard(it)]
        if not oq:
            cm = Counter(c for it in stds if (c := str(it.get("org") or "").strip()))
            og = Counter(o for it in stds for p in (it.get("drafting_orgs") or it.get("drafting_orgs_preview") or []) if (o := str(p).strip()))
            top = lambda c, n: [{"name": k, "count": v} for k, v in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[:n]]
            return {"ok": True, "generated_at": ts, "org_query": "", "total_standards": len(stds), "top_committees": top(cm, 15), "top_drafting_orgs": top(og, 20)}
        ql, out, stg = oq.lower(), [], Counter()
        for it in stds:
            orgs = [str(x) for x in (it.get("drafting_orgs") or it.get("drafting_orgs_preview") or [])]
            if ql in f"{it.get('org') or ''} {' '.join(orgs)} {it.get('title') or ''} {it.get('summary') or ''}".lower():
                stg[st := str(it.get("status") or "未标注")] += 1; out.append({**_it_base(it), "status": st, "drafting_orgs_count": it.get("drafting_orgs_count", len(orgs)),
                            "drafting_orgs": orgs, "drafting_orgs_preview": orgs[:3], "subcategory_code": classify_standard_subcategory(it)})
        return {"ok": True, "generated_at": ts, "org_query": oq, "matched_count": len(out), "stage_breakdown": dict(stg), "standards": out[:lim]}
    def _tool_radar_theses(self, a: Obj) -> Obj:
        upd, th = load_theses_from_dir(self.data_dir, self.library_dir)
        flt = filter_theses(th, lens=str(a.get("lens") or ""), category=str(a.get("category") or ""), query=str(a.get("query") or a.get("q") or ""))
        return {"ok": True, "updated_at": upd, "count": len(flt), "theses": flt}
    def _tool_radar_latest_digest(self, a: Obj) -> Obj:
        if (per := str(a.get("period") or "special").strip().lower()) not in ("special", "weekly", "monthly"):
            raise ValueError(f"Invalid period '{per}'")
        digs, key = self._digests(), str(a.get("key") or "").strip()
        if key:
            return next(({"ok": True, "period": p, "report": fn} for p in (per, "special", "weekly", "monthly")
                         if (fn := next((e for e in (digs.get(p) or []) if e.get("key") == key), None))), {"ok": False, "error": f"未找到指定期号或专题: {key}"})
        return next(({"ok": True, "period": p, "available_keys": [e.get("key") for e in pl], "report": pl[0]}
                     for p in ((per,) if digs.get(per) else ("special", "weekly", "monthly")) if (pl := digs.get(p))), {"ok": False, "error": "当前暂无可用研报"})
    def _tool_radar_framework_diagnose(self, a: Obj) -> Obj:
        return query_framework_matrix(self._fw(), diagnosis=str(a.get("diagnosis") or "").strip(),
                                      chain=str(a.get("chain") or "").strip(), q=str(a.get("query") or a.get("q") or "").strip())
    def _tool_radar_market_ledger(self, a: Obj) -> Obj:
        return query_market_ledgers(self._fw(), section=str(a.get("section") or "all").strip().lower(), q=str(a.get("query") or a.get("q") or "").strip())
    def _read_res(self, uri: str) -> Obj:
        if uri in ("radar://framework/4d-essence", "radar://taxonomy/2026-guidelines"):
            return {"uri": uri, "mimeType": "application/json", "text": json.dumps(self._fw() if "framework" in uri else self._tax(), ensure_ascii=False, indent=2)}
        if uri == "radar://llms/overview":
            if (lf := self.data_dir.parent / "llms.txt").is_file():
                txt = lf.read_text(encoding="utf-8")
            else:
                (ts, its), (_, th), dg = self._items(), load_theses_from_dir(self.data_dir, self.library_dir), self._digests()
                txt = build_llms_txt_content(generated_at=ts, public_items=its, taxonomy=self._tax(), theses=th,
                                             public_special=dg["special"], public_weekly=dg["weekly"], framework=self._fw())
            return {"uri": uri, "mimeType": "text/markdown", "text": txt}
        if uri == "radar://theses/all":
            upd, th = load_theses_from_dir(self.data_dir, self.library_dir)
            return {"uri": uri, "mimeType": "application/json", "text": json.dumps({"version": 1, "updated_at": upd, "count": len(th), "theses": th}, ensure_ascii=False, indent=2)}
        raise ValueError(f"Unknown resource URI: {uri}")
    def handle_message(self, msg: Any) -> Obj | list[Obj] | None:
        if isinstance(msg, list):
            return ([r for s in msg if (r := self.handle_message(s)) is not None] or None) if msg else _rpc_err(None, -32600, "Empty batch")
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
            return _rpc_err(msg.get("id") if isinstance(msg, dict) else None, -32600, "Invalid JSON-RPC 2.0 request")
        notif, rid, m, prm = "id" not in msg, msg.get("id"), msg.get("method"), msg.get("params")
        if not isinstance(m, str) or not m or (prm is not None and not isinstance(prm, dict)):
            return None if notif else _rpc_err(rid, -32600 if not isinstance(m, str) or not m else -32602, "Invalid request/params")
        ok, p = (lambda res: {"jsonrpc": "2.0", "id": rid, "result": res}), (prm or {})
        if m.startswith("notifications/") or notif:
            return None if notif else ok({})
        if m == "initialize":
            return ok({"protocolVersion": MCP_PROTOCOL_VERSION, "serverInfo": {"name": "embodied-standard-radar", "version": "2.0.0"},
                       "capabilities": {"tools": {"listChanged": False}, "resources": {"subscribe": False, "listChanged": False}},
                       "instructions": "具身智能与标准动态雷达 MCP Server：行业判断、出货融资台账、路线分歧与 50 子门类合规自检。"})
        if m in ("ping", "tools/list", "resources/list"):
            return ok({} if m == "ping" else ({"tools": list(TOOL_DEFINITIONS)} if m == "tools/list" else {"resources": list(RESOURCE_DEFINITIONS)}))
        if m == "resources/read":
            if not isinstance(u := p.get("uri"), str) or not u.strip():
                return _rpc_err(rid, -32602, "Missing 'uri'")
            try:
                return ok({"contents": [self._read_res(u.strip())]})
            except ValueError as e:
                return _rpc_err(rid, -32602, str(e))
        if m == "tools/call":
            tn, ta = p.get("name"), p.get("arguments")
            if not isinstance(tn, str) or tn not in _KNOWN_TOOLS or (ta is not None and not isinstance(ta, dict)):
                return _rpc_err(rid, -32602, f"Invalid tool call: {tn}")
            try:
                res = getattr(self, f"_tool_{tn}")(ta or {})
            except ValueError as e:
                return _rpc_err(rid, -32602, f"Invalid params: {e}")
            return ok({"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=2)}], "structuredContent": res, "isError": False})
        return _rpc_err(rid, -32601, f"Method not found: {m}")
def serve_mcp_stream(server: RadarMcpServer, instream: BinaryIO | None = None, outstream: BinaryIO | None = None) -> int:
    inp, out = (instream if instream is not None else sys.stdin.buffer), (outstream if outstream is not None else sys.stdout.buffer)
    def _send(payload: Any, framed: bool) -> None:
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        out.write((f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii") + raw) if framed else (raw + b"\n")); out.flush()
    while line := inp.readline():
        if not (st := line.strip()):
            continue
        if framed := st.lower().startswith(b"content-length:"):
            try:
                if not (0 <= (clen := int(st.split(b":", 1)[1].strip().decode("ascii"))) <= MAX_FRAME_BYTES):
                    raise ValueError
            except (ValueError, UnicodeDecodeError):
                while (h := inp.readline()) and h not in (b"\r\n", b"\n"):
                    pass
                _send(_rpc_err(None, -32700, "Invalid Content-Length"), True)
                continue
            while (h := inp.readline()) and h not in (b"\r\n", b"\n"):
                pass
            chunks, rem = [], clen
            while rem > 0 and (ch := inp.read(rem)):
                chunks.append(ch); rem -= len(ch)
            raw_b = b"".join(chunks)
        else:
            raw_b = st
        try:
            msg = json.loads(raw_b.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            _send(_rpc_err(None, -32700, "Parse error"), framed)
            continue
        if (resp := server.handle_message(msg)) is not None:
            _send(resp, framed)
    return 0
def run_stdio_mcp_server(data_dir: str | Path | None = None, *, library_dir: str | Path | None = None) -> int:
    buf = sys.stdin.buffer if hasattr(sys.stdin.buffer, "readline") else io.BufferedReader(sys.stdin.buffer)
    return serve_mcp_stream(RadarMcpServer(data_dir=data_dir, library_dir=library_dir), buf, sys.stdout.buffer)
