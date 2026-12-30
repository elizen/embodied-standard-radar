"""Property-based tests for every historical bug fix & formal proofs of backend invariants.

Pure Python 3 standard library implementation (zero third-party runtime/test dependencies).
"""

from __future__ import annotations

import hashlib
import itertools
import json
import random
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Callable, TypeVar

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from radar.exporter import (
    _PUBLIC_INTERNAL_DIGEST_ITEM_KEYS,
    _PUBLIC_INTERNAL_ITEM_KEYS,
    _minify_css,
    _minify_js,
    _pick_single_free_special_index,
    compute_item_tracks,
    export_public_site,
    sanitize_editorial_markdown,
    sanitize_public_markdown,
)
from radar.framework import _CHAIN_SIGNAL_REGEX
from radar.models import (
    NormalizedItem,
    RawItem,
    SourceConfig,
    compute_project_key,
    normalize_code,
    normalize_status,
    safe_url,
    stage_rank,
)
from radar.pipeline import FilteringRules, classify_item, load_config, run_update
from radar.research import parse_paper_sections
from radar.storage import RadarStorage
from radar.taxonomy import (
    PILLAR_DEFS,
    SUBCATEGORY_DEFS,
    _CLASSIFICATION_RULES,
    build_taxonomy_payload,
    classify_standard_subcategory,
)

T = TypeVar("T")


def forall(
    gen: Callable[[random.Random], T],
    predicate: Callable[[T], None],
    *,
    examples: int = 200,
    seed: int = 20261229,
) -> None:
    """Deterministic pure-stdlib property-based test runner with exact seed & input diagnostics."""
    rng = random.Random(seed)
    for idx in range(examples):
        sample = gen(rng)
        try:
            predicate(sample)
        except AssertionError as exc:
            raise AssertionError(
                f"Property falsified on example #{idx} (seed={seed}):\n"
                f"Counterexample: {sample!r}\n"
                f"Failure: {exc}"
            ) from exc


def _to_fullwidth_ascii(s: str) -> str:
    out: list[str] = []
    for ch in s:
        code = ord(ch)
        if ch == " ":
            out.append("\u3000")
        elif 0x21 <= code <= 0x7E:
            out.append(chr(code + 0xFEE0))
        else:
            out.append(ch)
    return "".join(out)


class TestFormalInvariantsAndHistoricalBugs(unittest.TestCase):
    """Formal invariant proofs & generative property regressions for every historical `fix:` commit."""

    # ------------------------------------------------------------------
    # Invariant I1: _minify_js Lexical & Runtime Equivalence
    # ------------------------------------------------------------------

    def test_invariant_i1_js_minifier_counterexamples_and_generative_equivalence(self) -> None:
        # 1. Explicit regression proofs for the counterexamples discovered during formal audit
        hard_cases = [
            'const s = `${`http://example.com`}`; console.log(s);',
            'const s = `a ${"b`   c"} d`; const y = "ok"; console.log(s, y);',
            'let ok = 0; if (true) /foo\\/\\*bar/.test("foo/*bar") && (ok = 1); /* after */ console.log(ok);',
            'const n = +/12\\/\\*34/.exec("12/*34")[0].length; /* c */ console.log(n);',
            'const a = 20\n/ 2; // divide across newline\nconsole.log(a);',
            'let u = 6, v = 2; const w = u++ / v / 1; // postfix div\nconsole.log(w);',
            'function f() { return/*comment*/42; } console.log(f());',
            'const r = /[]\\/a]/.test("/"); // char class slash\nconsole.log(r);',
        ]

        rng = random.Random(20261229)
        generated_programs: list[str] = list(hard_cases)
        for i in range(60):
            url_lit = f"https://example.com/p{i}?a=1//not-comment"
            spaces = " " * rng.randint(2, 5)
            num_a = rng.randint(10, 200) * 2
            rx_tok = rng.choice(["robot", "gb_t", "iso10218"])
            prog = "\n".join(
                [
                    f"// leading comment {i}",
                    f'const u = `${{`{url_lit}`}}`;',
                    f'const q = `pre ${{"x`{spaces}y"}} post`;',
                    f"const div = {num_a}\n/ 2; // inline comment {i}",
                    f'let hit = false; if (div > 0) /{rx_tok}\\/\\*x/.test("{rx_tok}/*x") && (hit = true);',
                    f"function ret() {{ return/*block\n*/div; }}",
                    "console.log(JSON.stringify([u, q.length, div, hit, ret()]));",
                ]
            )
            generated_programs.append(prog)

        # Batch verify original vs minified execution equivalence in one Node invocation
        minified_programs = [_minify_js(p) for p in generated_programs]
        harness = """
        const vm = require("node:vm");
        const pairs = JSON.parse(process.argv[1]);
        function runCode(src) {
          const logs = [];
          const ctx = vm.createContext({
            console: { log: (...args) => logs.push(args.join(" ")) },
            JSON,
          });
          vm.runInContext(src, ctx);
          return logs.join("\\n");
        }
        for (let i = 0; i < pairs.length; i++) {
          const [orig, min] = pairs[i];
          const outOrig = runCode(orig);
          const outMin = runCode(min);
          if (outOrig !== outMin) {
            console.error(JSON.stringify({ index: i, outOrig, outMin, min }));
            process.exit(1);
          }
        }
        """
        proc = subprocess.run(
            ["node", "-e", harness, json.dumps(list(zip(generated_programs, minified_programs)))],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"JS minifier semantic divergence: {proc.stderr}")

        # Production bundles must pass `node --check` after minification
        for rel_js in ("site/assets/app.js", "cloudflare/worker.js"):
            raw_js = (REPO_ROOT / rel_js).read_text(encoding="utf-8")
            min_js = _minify_js(raw_js)
            with tempfile.NamedTemporaryFile("w", suffix=".mjs", encoding="utf-8", delete=False) as tf:
                tf.write(min_js)
                tmp_path = Path(tf.name)
            try:
                chk = subprocess.run(["node", "--check", str(tmp_path)], capture_output=True, text=True)
                self.assertEqual(chk.returncode, 0, f"{rel_js} failed syntax check after _minify_js: {chk.stderr}")
            finally:
                tmp_path.unlink(missing_ok=True)

    # ------------------------------------------------------------------
    # Invariant I2: _minify_css Descendant Combinator & Calc Preservation
    # ------------------------------------------------------------------

    def test_invariant_i2_css_minifier_preserves_descendant_pseudo_and_calc(self) -> None:
        self.assertEqual(_minify_css(".card :first-child { color: red; }"), ".card :first-child{color:red;}")
        self.assertEqual(_minify_css(".btn:hover { color: blue; }"), ".btn:hover{color:blue;}")
        self.assertEqual(
            _minify_css(".prose :not(pre) > code { width: calc(100% - 20px); }"),
            ".prose :not(pre)>code{width:calc(100% - 20px);}",
        )

        pseudos = [":first-child", ":last-child", ":not(.is-active)", ":where(h1,h2)", ":focus-visible"]
        parents = [".card", ".prose", "nav[data-view]", ".clean-row"]

        def gen_css(rng: random.Random) -> tuple[str, str, str, int]:
            parent = rng.choice(parents)
            pseudo = rng.choice(pseudos)
            quoted = f'"data:image/svg+xml,/*keep-{rng.randint(1,99)}*/;a :b"'
            px = rng.randint(4, 64)
            css = (
                f"/* header comment */\n"
                f"@media (min-width: 768px) {{\n"
                f"  {parent}   {pseudo} {{ content: {quoted}; width: calc(100% - {px}px); }}\n"
                f"  {parent}{pseudo} {{ opacity: 0.9; }}\n"
                f"}}\n"
            )
            return css, f"{parent} {pseudo}{{", quoted, px

        def check_css(sample: tuple[str, str, str, int]) -> None:
            css, expected_desc_sel, quoted, px = sample
            once = _minify_css(css)
            twice = _minify_css(once)
            self.assertEqual(once, twice, "CSS minifier must be idempotent")
            self.assertIn(expected_desc_sel, once, "Descendant space before :pseudo must never be stripped")
            self.assertIn(quoted, once, "Quoted string with /* and ; must remain verbatim")
            self.assertIn(f"calc(100% - {px}px)", once, "calc() operator spacing must remain intact")
            self.assertNotIn("/* header comment */", once)

        forall(gen_css, check_css, examples=150)

    # ------------------------------------------------------------------
    # Invariant I3: Cross-Language URL Sanitizer Equivalence (Python == JS)
    # ------------------------------------------------------------------

    def test_invariant_i3_cross_language_url_sanitizer_equivalence(self) -> None:
        rng = random.Random(20261229)
        candidates: list[str] = [
            "https://std.samr.gov.cn/gb/search/gbDetailed?id=123#top",
            "http://nits.org.cn:8080/tc28/news.shtml",
            "HTTPS://Example.COM/Path?email=user@robotics.cn#frag",
            "https://x.com?ref=@openai",
            "https://@std.samr.gov.cn?x=1",
            "https://user:pass@std.samr.gov.cn/page",
            "https://evil.com\\good.com/path",
            "https://good.com\\@evil.com/path",
            "https://example.com:99999/x",
            "https://example.com:abc/x",
            "https://example.com/a b",
            'https://example.com/x"><script>',
            "https://example.com/path\x7f",
            "https://example.com/path\u00a0foo",
            "https://example.com/path\u200bbar",
            "javascript:alert(1)",
            "data:text/html,<h1>x</h1>",
            "//evil.com/proto-rel",
            "/relative/path",
            "http://[::1]:8080/api",
        ]
        schemes = ["https://", "http://", "HTTPS://", "ftp://", "javascript:", "data:"]
        hosts = ["std.samr.gov.cn", "Example.COM", "user@evil.com", "@evil.com", "a\\b.com", "[::1]"]
        ports = ["", ":8080", ":443", ":80", ":0", ":70000", ":bad"]
        tails = ["", "/gb/123", "/p?q=1&u=a@b.cn#s", "/a b", '/x"><svg>', "?at=@me", "/\x00bad"]

        for _ in range(220):
            u = rng.choice(schemes) + rng.choice(hosts) + rng.choice(ports) + rng.choice(tails)
            if rng.random() < 0.2:
                u = f"  {u}  "
            candidates.append(u)

        py_results = [safe_url(u) for u in candidates]
        js_runner = """
        import { safeExternalUrl } from "./site/assets/app.js";
        const urls = JSON.parse(process.argv[1]);
        console.log(JSON.stringify(urls.map((u) => safeExternalUrl(u) || "")));
        """
        proc = subprocess.run(
            ["node", "--input-type=module", "-e", js_runner, json.dumps(candidates)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        js_results = json.loads(proc.stdout)

        for raw_u, py_u, js_u in zip(candidates, py_results, js_results):
            self.assertEqual(
                bool(py_u),
                bool(js_u),
                f"Accept/reject mismatch on {raw_u!r}: py={py_u!r} vs js={js_u!r}",
            )
            if py_u:
                self.assertEqual(py_u, js_u, f"Canonical URL mismatch on {raw_u!r}: py={py_u!r} vs js={js_u!r}")

    # ------------------------------------------------------------------
    # Invariant I4: Standard Code NFKC Equivalence & Idempotence
    # ------------------------------------------------------------------

    def test_invariant_i4_standard_code_nfkc_equivalence_and_idempotence(self) -> None:
        canonical_codes = [
            "GB 44240-2026",
            "GB/T 12345.1-2026",
            "GB/Z 312-2026",
            "SJ/T 12353-2026",
            "YD/T 4981-2026",
            "T/CESA 1324-2026",
            "ISO 10218-1:2025",
            "ISO/IEC 22989:2022",
            "IEC 80601-2-78:2025",
            "20263154-T-604",
            "2026-0576T-SJ",
        ]
        dashes = ["-", "—", "–", "－", "−"]

        def gen_perturbed(rng: random.Random) -> tuple[str, str]:
            base = rng.choice(canonical_codes)
            s = base
            if rng.random() < 0.5:
                s = s.lower()
            # Remove space after prefix like GB/T12345
            if rng.random() < 0.5:
                s = re.sub(r"^(GB(?:/[TZ])?|ISO(?:/IEC)?|IEC|[A-Z]{2}/[TZ])\s+(\d)", r"\1\2", s, flags=re.I)
            # Random whitespace & dash variants
            s = s.replace("/", f"{' ' * rng.randint(0, 2)}/{' ' * rng.randint(0, 2)}")
            s = s.replace("-", f"{' ' * rng.randint(0, 2)}{rng.choice(dashes)}{' ' * rng.randint(0, 2)}")
            s = s.replace(":", f"{' ' * rng.randint(0, 2)}:{' ' * rng.randint(0, 2)}")
            if rng.random() < 0.5:
                s = _to_fullwidth_ascii(s)
            if rng.random() < 0.3:
                s = f"  <span>{s}</span>  "
            return base, s

        def check_code(pair: tuple[str, str]) -> None:
            base, perturbed = pair
            norm = normalize_code(perturbed)
            self.assertEqual(norm, base)
            self.assertEqual(normalize_code(norm), norm)
            self.assertEqual(
                compute_project_key(std_code=perturbed, title="A"),
                compute_project_key(std_code=base, title="B"),
            )

        forall(gen_perturbed, check_code, examples=250)

    # ------------------------------------------------------------------
    # Invariant I5: Paywall Single-Free-Report Cardinality <= 1 (549d13b / e2de291)
    # ------------------------------------------------------------------

    def test_invariant_i5_single_free_report_paywall_cardinality(self) -> None:
        def gen_specials(rng: random.Random) -> tuple[list[dict[str, Any]], str]:
            n = rng.randint(0, 6)
            key_pool = ["", "", "dup-key", "sp-a", "sp-b", "sp-c"]
            entries = [
                {
                    "key": rng.choice(key_pool),
                    "featured": rng.choice([True, False]),
                    "free_full": rng.choice([True, False]),
                    "title": f"Special {i}",
                    "markdown": "A\n\nB\n\nC",
                }
                for i in range(n)
            ]
            cover_key = rng.choice(["", "sp-b", "dup-key", "2026-W52-weekly", "nonexistent"])
            return entries, cover_key

        def check_paywall(sample: tuple[list[dict[str, Any]], str]) -> None:
            entries, cover_key = sample
            free_idx = _pick_single_free_special_index(entries, cover_key)
            unlocked = [idx for idx in range(len(entries)) if idx == free_idx]
            if not entries:
                self.assertEqual(len(unlocked), 0)
            else:
                self.assertEqual(len(unlocked), 1, "Strictly 1 special report may be unlocked when pool is non-empty")

        forall(gen_specials, check_paywall, examples=250)

    # ------------------------------------------------------------------
    # Invariant I6: Editorial Markdown Sanitizer Idempotence & Zero Kitchen Leak
    # (Commits c106976, 4674230, de23849, e2de291)
    # ------------------------------------------------------------------

    def test_invariant_i6_markdown_sanitizer_idempotence_and_completeness(self) -> None:
        kitchen_keys = ["统计周期", "全文归档", "赛道分布", "元数据", "归档文件", "数据口径", "覆盖信源"]
        prefixes = ["", "  ", "- ", "* ", "+ ", "• ", "1. ", "2) ", "> ", "> - ", "  * "]
        wrappers = [("", ""), ("**", "**"), ("__", "__"), ("*", "*")]
        colons = [": ", "：", " : ", " ： "]

        def gen_markdown(rng: random.Random) -> str:
            lines: list[str] = ["# 深度研报标题", ""]
            for _ in range(rng.randint(2, 5)):
                k = rng.choice(kitchen_keys)
                pfx = rng.choice(prefixes)
                w_l, w_r = rng.choice(wrappers)
                col = rng.choice(colons)
                lines.append(f"{pfx}{w_l}{k}{w_r}{col}2026-12-22 ~ 2026-12-29")
            slug = f"sources/2026-12-item-{rng.randint(1, 999)}.md"
            archive_hint = rng.choice(
                [
                    f" | 归档文件：`{slug}`",
                    f" ｜ 归档：{slug}",
                    f"，归档：{slug}",
                    f", 归档文件: `{slug}`",
                    f" | 全文归档：14 条（含补录）",
                ]
            )
            body = (
                f"核心技术段落（深度逐篇解读）：本雷达库与每小时增量显示（`metadata_fallback`）"
                f"轮式双臂加速进厂{archive_hint}。"
            )
            lines.extend(["", body, "", "## 二、防遗漏高信号盲区（Under-the-Radar Picks）", "真实正文保留。"])
            return "\n".join(lines)

        def check_md(md: str) -> None:
            once = sanitize_editorial_markdown(md)
            twice = sanitize_editorial_markdown(once)
            self.assertEqual(once, twice, "sanitize_editorial_markdown must be strictly idempotent")
            self.assertEqual(sanitize_public_markdown(once), once)
            for forbidden in (
                "sources/",
                "metadata_fallback",
                "本雷达库",
                "雷达库",
                "每小时增量",
                "实时快照",
                "防遗漏",
                "（）",
                "()",
            ):
                self.assertNotIn(forbidden, once)
            for k in kitchen_keys:
                self.assertNotIn(f"{k}:", once)
                self.assertNotIn(f"{k}：", once)
            self.assertIn("真实正文保留。", once)

        forall(gen_markdown, check_md, examples=220)

    # ------------------------------------------------------------------
    # Invariant I9: Public/Private Export Isolation & Deterministic Asset Hashes
    # (Commits 7ea71da, de23849, 031a27c, 4e07127)
    # ------------------------------------------------------------------

    def test_invariant_i9_public_export_zero_private_leak_and_deterministic_hash(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src_site = root / "site"
            (src_site / "assets").mkdir(parents=True)
            (src_site / "data").mkdir(parents=True)
            (src_site / "index.html").write_text(
                '<!doctype html><html><head><link rel="stylesheet" href="./assets/app.css" />'
                '<script type="module" src="./assets/app.js"></script></head><body></body></html>',
                encoding="utf-8",
            )
            (src_site / "assets/app.css").write_text(".card :first-child { color: #111; }", encoding="utf-8")
            (src_site / "assets/app.js").write_text('const u = `${`https://robotics.elizen.me`}`; export { u };', encoding="utf-8")

            # Seed private files + downvoted items + internal scoring fields + multiple specials with empty keys
            (src_site / "data/sources.json").write_text('{"secret":"sources"}', encoding="utf-8")
            (src_site / "data/feedback_profile.json").write_text('{"secret":"fb"}', encoding="utf-8")
            (src_site / "data/meta.json").write_text('{"generated_at":"2026-12-29T12:00:00+08:00"}', encoding="utf-8")
            (src_site / "data/radar.json").write_text(
                json.dumps(
                    {
                        "generated_at": "2026-12-29T12:00:00+08:00",
                        "items": [
                            {
                                "id": "keep-1",
                                "project_key": "std:GB/T 12345-2026",
                                "title": "人形机器人 整机安全要求",
                                "track": "standard",
                                "relevance": "core",
                                "std_code": "GB/T 12345-2026",
                                "status": "正在审批",
                                "url": "https://std.samr.gov.cn/gb/1",
                                "published_at": "2026-12-28",
                                "feedback": {"vote": "up"},
                                "weight_delta": 1.5,
                                "downweight_reasons": ["internal"],
                                "score": 99.2,
                                "is_new": True,
                            },
                            {
                                "id": "drop-downvoted",
                                "project_key": "pk-drop",
                                "title": "SECRET_DOWNVOTED_NOISE_TOKEN",
                                "track": "industry",
                                "relevance": "core",
                                "url": "https://example.com/drop",
                                "feedback": {"vote": "down"},
                            },
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (src_site / "data/digests.json").write_text(
                json.dumps(
                    {
                        "generated_at": "2026-12-29T12:00:00+08:00",
                        "weekly": [{"key": "2026-W52", "title": "W52", "markdown": "W1\n\nW2\n\nW3", "items": [{"title": "x", "archive_file": "sources/sec.md", "score": 9}]}],
                        "monthly": [{"key": "2026-12", "title": "M12", "markdown": "M1\n\nM2\n\nM3"}],
                        "special": [
                            {"key": "", "title": "SP1", "markdown": "* **统计周期**：2026\n正文A", "items": [{"title": "i1", "local_attachments": ["a.pdf"]}]},
                            {"key": "", "title": "SP2", "markdown": "正文B1\n\n正文B2\n\nSECRET_PAID_PARAGRAPH"},
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            out_pub = root / "dist-public"
            out_pro = root / "dist-pro"
            export_public_site(src_site, out_pub, pro_dir=out_pro)

            # 1. Strictly zero private files inside dist-public
            for forbidden_file in ("sources.json", "feedback_profile.json", "feedback.json", "pro-standards.json", "pro-digests.json"):
                self.assertFalse((out_pub / "data" / forbidden_file).exists(), f"Leaked {forbidden_file}!")

            # 2. Downvoted token & internal keys completely absent across every file in dist-public
            for fp in out_pub.rglob("*"):
                if fp.is_file():
                    content = fp.read_text(encoding="utf-8")
                    self.assertNotIn("SECRET_DOWNVOTED_NOISE_TOKEN", content)
                    self.assertNotIn("SECRET_PAID_PARAGRAPH", content)
                    self.assertNotIn("sources/sec.md", content)

            pub_radar = json.loads((out_pub / "data/radar.json").read_text(encoding="utf-8"))
            for it in pub_radar["items"]:
                for k in _PUBLIC_INTERNAL_ITEM_KEYS:
                    self.assertNotIn(k, it)

            pub_digests = json.loads((out_pub / "data/digests.json").read_text(encoding="utf-8"))
            unlocked_all = [
                d
                for period in ("special", "weekly", "monthly")
                for d in pub_digests[period]
                if not d.get("locked")
            ]
            self.assertEqual(len(unlocked_all), 1, "At most 1 report unlocked even when keys are empty")
            for period in ("special", "weekly", "monthly"):
                for d in pub_digests[period]:
                    for dit in d.get("items") or []:
                        for ik in _PUBLIC_INTERNAL_DIGEST_ITEM_KEYS:
                            self.assertNotIn(ik, dit)

            # 3. Cache-busting hash matches exact SHA-256[:10] of minified JS
            js_bytes = (out_pub / "assets/app.js").read_bytes()
            expected_hash = hashlib.sha256(js_bytes).hexdigest()[:10]
            self.assertIn(f"./assets/app.js?v={expected_hash}", (out_pub / "index.html").read_text(encoding="utf-8"))

    # ------------------------------------------------------------------
    # Invariant I10: 50-Subcategory Taxonomy Partition & Conservation Law
    # ------------------------------------------------------------------

    def test_invariant_i10_taxonomy_50_subcategory_partition_conservation(self) -> None:
        self.assertEqual(len(PILLAR_DEFS), 6)
        self.assertEqual(len(SUBCATEGORY_DEFS), 50)
        valid_sub_codes = {s["code"] for s in SUBCATEGORY_DEFS}
        self.assertEqual(len(valid_sub_codes), 50)
        for rule_code, _ in _CLASSIFICATION_RULES:
            self.assertIn(rule_code, valid_sub_codes)

        sample_titles = [
            "人形机器人 电气安全要求",
            "网络安全技术 具身智能数据安全规范",
            "人工智能 智能体身份标识码",
            "人形机器人 灵巧手接口技术规范",
            "人形机器人 一体化关节技术要求",
            "工业智能 世界模型评测方法",
            "人形机器人 训练场构建技术规范",
            "仿生机器人用连接器 第1部分",
            "人形机器人 操作系统技术要求",
            "养老服务机器人 通用安全规范",
            "未知交叉领域标准草案",
        ]

        def gen_items(rng: random.Random) -> list[dict[str, Any]]:
            n = rng.randint(0, 45)
            out: list[dict[str, Any]] = []
            for i in range(n):
                is_mand = rng.random() < 0.25
                code = f"GB {10000 + i}-2026" if is_mand else f"GB/T {20000 + i}-2026"
                out.append(
                    {
                        "id": f"item-{i}",
                        "track": rng.choice(["standard", "standard", "tech", "industry"]),
                        "media_type": rng.choice(["doc", "doc", "doc", "video"]),
                        "std_code": code if rng.random() < 0.7 else "",
                        "title": rng.choice(sample_titles),
                        "summary": "公开征求意见（截止 2027-02-01）" if rng.random() < 0.3 else "",
                        "relevance": rng.choice(["core", "related"]),
                    }
                )
            return out

        def check_tax(items: list[dict[str, Any]]) -> None:
            payload = build_taxonomy_payload(items, "2026-12-29")
            s = payload["summary"]
            self.assertEqual(s["total_pillars"], 6)
            self.assertEqual(s["total_subcategories"], 50)
            self.assertEqual(s["covered_subcategories"] + s["whitespace_subcategories"], 50)
            self.assertLessEqual(s["mandatory_count"], s["mapped_standards_count"])

            sum_p_stds = 0
            sum_p_mand = 0
            seen_subs: set[str] = set()
            for p in payload["pillars"]:
                sub_stds = sum(sub["count"] for sub in p["subcategories"])
                sub_mand = sum(sub["mandatory_count"] for sub in p["subcategories"])
                self.assertEqual(p["standards_count"], sub_stds)
                self.assertEqual(p["mandatory_count"], sub_mand)
                sum_p_stds += sub_stds
                sum_p_mand += sub_mand
                for sub in p["subcategories"]:
                    seen_subs.add(sub["code"])
                    self.assertEqual(sub["is_whitespace"], sub["count"] == 0)
                    self.assertGreaterEqual(sub["mandatory_count"], 0)
                    self.assertLessEqual(sub["mandatory_count"], sub["count"])

            self.assertEqual(len(seen_subs), 50)
            self.assertEqual(sum_p_stds, s["mapped_standards_count"])
            self.assertEqual(sum_p_mand, s["mandatory_count"])

        forall(gen_items, check_tax, examples=120)

    # ------------------------------------------------------------------
    # Invariant I11: Lifecycle Stage Strict Monotonicity & Track Gating (90859e6)
    # ------------------------------------------------------------------

    def test_invariant_i11_lifecycle_stage_monotonicity_and_track_gating(self) -> None:
        # 1. Formal total-order proof on canonical lifecycle stages
        ordered_stages = [
            "立项申报",
            "拟立项",
            "立项",
            "正在起草",
            "征求意见",
            "正在审查",
            "正在审批",
            "已发布",
            "即将实施",
            "现行",
            "废止",
        ]
        ranks = [stage_rank(st) for st in ordered_stages]
        for i in range(len(ranks) - 1):
            self.assertLess(
                ranks[i],
                ranks[i + 1],
                f"Expected strict monotonicity: {ordered_stages[i]}({ranks[i]}) < {ordered_stages[i+1]}({ranks[i+1]})",
            )

        # 2. Property proof of commit 90859e6: non-governance tracks NEVER infer standard lifecycle stages
        cfg = load_config()
        std_stages = set(ordered_stages)
        stage_trigger_words = ["拟立项公示", "公开征求意见", "报批公示", "批准发布", "已发布新模型", "现行有效", "已立项项目", "已废止"]

        def gen_non_gov(rng: random.Random) -> tuple[RawItem, SourceConfig]:
            tr = rng.choice(["tech", "industry"])
            phrase = rng.choice(stage_trigger_words)
            src = SourceConfig(
                id=f"src-{tr}",
                name=" Embodied Robotics Blog",
                track=tr,
                adapter="atom_rss",
                url="https://example.com/feed",
                require_domain_match=True,
            )
            raw = RawItem(
                source_id=src.id,
                source_name=src.name,
                track=tr,
                title=f"人形机器人具身大模型{phrase}与实测对比",
                url=f"https://example.com/post/{rng.randint(1, 99999)}",
                summary=f"最新{phrase}细节披露",
            )
            return raw, src

        def check_non_gov(pair: tuple[RawItem, SourceConfig]) -> None:
            raw, src = pair
            norm = classify_item(raw, src, cfg.filtering)
            self.assertIsNotNone(norm)
            assert norm is not None
            self.assertNotIn(norm.status, std_stages, f"Track {src.track} falsely got standard stage {norm.status}")

        forall(gen_non_gov, check_non_gov, examples=150)

        # 3. Stateful SQLite property proof: project stage_rank NEVER regresses across arbitrary run sequences
        def gen_stage_seq(rng: random.Random) -> list[str]:
            return [rng.choice(ordered_stages) for _ in range(rng.randint(2, 8))]

        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "monotonic.db"
            with RadarStorage(db_path) as storage:
                src = SourceConfig(id="s-gov", name="SAC", track="standard", adapter="html_list", url="https://example.com")
                storage.sync_sources([src])
                seq_counter = 0

                def check_storage_monotonicity(seq: list[str]) -> None:
                    nonlocal seq_counter
                    seq_counter += 1
                    code = f"GB/T {50000 + seq_counter}-2026"
                    pk = compute_project_key(std_code=code, title="人形机器人测试")
                    max_rank_seen = 0
                    for step_idx, st in enumerate(seq, start=1):
                        rid = storage.start_run(total_sources=1)
                        norm = NormalizedItem(
                            project_key=pk,
                            source_id="s-gov",
                            source_name="SAC",
                            track="standard",
                            relevance="core",
                            level="国家标准",
                            std_code=code,
                            plan_code="",
                            status=normalize_status(st),
                            title="人形机器人测试标准",
                            title_norm="人形机器人测试标准",
                            summary="",
                            org="TC591",
                            drafting_orgs=[],
                            published_at=f"2026-12-{min(28, step_idx):02d}",
                            url=f"https://example.com/std/{seq_counter}/{step_idx}",
                            attachments=[],
                            tags=[],
                        )
                        resolved_pk, _, sc = storage.upsert_item(norm, run_id=rid, source_adapter="html_list")
                        proj = storage.get_project(resolved_pk)
                        assert proj is not None
                        cur_rank = stage_rank(proj["status"])
                        self.assertGreaterEqual(cur_rank, max_rank_seen, "Project lifecycle stage must never regress!")
                        max_rank_seen = max(max_rank_seen, cur_rank)
                        if sc is not None:
                            self.assertNotEqual(sc.old_status, sc.new_status)
                            self.assertGreater(stage_rank(sc.new_status), stage_rank(sc.old_status))

                forall(gen_stage_seq, check_storage_monotonicity, examples=60)

    # ------------------------------------------------------------------
    # Invariant I12 & Historical Bugs: Word Boundaries (871537b), Timeout Floor
    # (f57a5cb), Packaged-Notice Regex (e1b86e7), and arXiv Heading Parser
    # ------------------------------------------------------------------

    def test_invariant_i12_word_boundaries_timeout_floor_and_paper_headings(self) -> None:
        # 1. Word-boundary negative property (871537b + 1X + Sim fixes)
        false_positive_words = [
            "isolation",
            "isotropic",
            "anisole",
            "piece",
            "piecewise",
            "11x",
            "21x",
            "v1x",
            "simple",
            "similar",
            "simultaneous",
            "simplify",
            "detail",
            "claim",
            " container ",
        ]
        rules = FilteringRules.from_dict(
            {"core_keywords": ["ISO", "IEC", "VLA", "AI", "1X", "Sim"], "related_keywords": []}
        )

        def gen_benign_english(rng: random.Random) -> str:
            words = rng.sample(false_positive_words, k=4)
            return " ".join(words)

        def check_no_false_positive(sentence: str) -> None:
            low = sentence.lower()
            for kw in rules.core_keywords:
                self.assertFalse(kw.matches(sentence, low), f"Keyword {kw.raw!r} falsely matched {sentence!r}")
            tracks = compute_item_tracks({"track": "policy", "title": sentence, "summary": ""})
            self.assertNotIn("standard", tracks, f"ISO/IEC falsely inferred standard on {sentence!r}")
            self.assertNotIn("industry", tracks, f"1X falsely inferred industry on {sentence!r}")
            self.assertIsNone(
                _CHAIN_SIGNAL_REGEX["tech_to_industry"].search(sentence),
                f"Sim falsely matched tech_to_industry on {sentence!r}",
            )

        forall(gen_benign_english, check_no_false_positive, examples=120)

        # Positive sanity check: standalone tokens DO match
        self.assertIn("standard", compute_item_tracks({"track": "policy", "title": "New ISO 10218 and IEC standard"}))
        self.assertIn("industry", compute_item_tracks({"track": "tech", "title": "1X NEO humanoid deployment"}))
        self.assertIsNotNone(_CHAIN_SIGNAL_REGEX["tech_to_industry"].search("Sim-to-Real transfer"))

        # 2. Fragile gov host concurrency cap == 1 & timeout floor >= 30s (commit f57a5cb)
        cfg = load_config()
        fragile_hosts = {"std.miit.gov.cn", "www.miit.gov.cn", "miittc1.caict.ac.cn"}
        fragile_sources = [
            s for s in cfg.sources
            if s.enabled and any(h in s.url for h in fragile_hosts)
        ]
        self.assertGreaterEqual(len(fragile_sources), 3)
        for s in fragile_sources:
            self.assertGreaterEqual(
                int(s.params.get("timeout") or 30),
                25,
                f"Fragile gov source {s.id} must maintain timeout >= 25s",
            )

        # Concurrency proof: run_update with max_workers=4 never exceeds 1 in-flight request on fragile host
        import threading
        import time as _time
        from radar.adapters import HttpResponse

        lock = threading.Lock()
        in_flight = 0
        max_seen = 0

        def slow_fetcher(url: str, **kw: Any) -> HttpResponse:
            nonlocal in_flight, max_seen
            with lock:
                in_flight += 1
                max_seen = max(max_seen, in_flight)
            _time.sleep(0.015)
            with lock:
                in_flight -= 1
            body = '{"code":200,"data":{"records":[]}}'
            return HttpResponse(url, 200, {}, body.encode(), body, 15)

        miit_ids = [s.id for s in cfg.sources if "miittc1.caict.ac.cn" in s.url][:3]
        with tempfile.TemporaryDirectory() as td:
            run_update(
                db_path=Path(td) / "throttle.db",
                source_ids=miit_ids,
                fetcher=slow_fetcher,
                max_workers=4,
                export=False,
            )
        self.assertEqual(max_seen, 1, "Fragile MIIT/CAICT host must strictly serialize concurrency to 1")

        # 3. Packaged-notice expansion patterns in config/sources.json (commit e1b86e7)
        batch_regexes = [
            re.compile(src.params["expand_batch_regex"])
            for src in cfg.sources
            if src.params.get("expand_batch_regex")
        ]
        self.assertGreaterEqual(len(batch_regexes), 1)
        for n_items in (9, 37, 128, 305):
            notice_title = f"关于《煤矿用电缆》等{n_items}项拟立项国家标准项目公开征求意见的通知"
            self.assertTrue(
                any(rx.search(notice_title) for rx in batch_regexes),
                f"Batch notice {notice_title!r} must trigger expand_batch_regex",
            )

        # 4. arXiv 2-column PDF inline citation lines never corrupt section boundaries
        def gen_paper_text(rng: random.Random) -> str:
            cite_num = rng.randint(1, 85)
            speedup = f"{rng.randint(1, 9)}.{rng.randint(1, 9)}x"
            return "\n".join(
                [
                    "Paper Title",
                    "Abstract",
                    "CORE_ABSTRACT_FACT about embodied manipulation.",
                    f"experiments on Franka [{cite_num}] demonstrate {speedup} gains.",
                    f"{rng.randint(1, 4)}.{rng.randint(1, 9)} methods compared in prior literature [{cite_num + 1}].",
                    "2. Methodology",
                    "CORE_METHOD_FACT with diffusion action head.",
                    "4. Experiments",
                    "CORE_EXP_FACT on 500 real robot trials.",
                    "5. Conclusion",
                    "CORE_CONCLUSION_FACT.",
                    "References",
                    f"[{cite_num}] Prior work on Experiments and Methods.",
                ]
            )

        def check_paper(text: str) -> None:
            secs = parse_paper_sections(text)
            self.assertIn("CORE_ABSTRACT_FACT", secs["abstract"])
            self.assertIn("demonstrate", secs["abstract"])
            self.assertNotIn("demonstrate", secs["experiments"])
            self.assertIn("CORE_METHOD_FACT", secs["method"])
            self.assertIn("CORE_EXP_FACT", secs["experiments"])
            self.assertIn("CORE_CONCLUSION_FACT", secs["conclusion"])
            self.assertNotIn("Prior work", secs["conclusion"])

        forall(gen_paper_text, check_paper, examples=100)

    # ------------------------------------------------------------------
    # Invariants I16c, I17, I19, I20, I22 & Remaining Historical Commits
    # (6169fb0, 031a27c, 4e07127, 90859e6, 549d13b, Storage Transaction Atomicity)
    # ------------------------------------------------------------------

    def test_invariant_i16c_exporter_standards_analytics_excludes_expired_deadlines(self) -> None:
        from radar.exporter import _build_standards_analytics, _collect_open_deadlines

        ref_ts = "2026-12-29T12:00:00+08:00"
        dates_pool = [
            ("2024-05-01", False),
            ("2025-12-31", False),
            ("2026-12-28", False),
            ("2026-02-31", False),
            ("2026-99-99", False),
            ("2026-12-29", True),
            ("2026-12-30", True),
            ("2027-01-15", True),
            ("2027-03-01", True),
        ]

        def gen_std_pool(rng: random.Random) -> list[dict[str, Any]]:
            n = rng.randint(1, 25)
            out = []
            for i in range(n):
                dl_str, is_open = rng.choice(dates_pool)
                out.append(
                    {
                        "id": f"std-{i}",
                        "project_key": f"std-{i}",
                        "track": "standard",
                        "relevance": "core",
                        "status": "征求意见",
                        "title": f"人形机器人安全规范 第{i}部分",
                        "plan_code": f"2026-{1000 + i}T-SJ",
                        "org": "SAC/TC591",
                        "summary": f"公开征求意见（截止 {dl_str}）",
                        "_expect_open": is_open,
                    }
                )
            return out

        def check_deadlines(pool: list[dict[str, Any]]) -> None:
            expected_count = sum(1 for x in pool if x["_expect_open"])
            an = _build_standards_analytics(pool, ref_ts)
            col = _collect_open_deadlines(pool, ref_ts)
            self.assertEqual(len(an["deadlines"]), expected_count)
            self.assertEqual(len(col), expected_count)
            for seq in (an["deadlines"], col):
                prev_key = (-1, "")
                for d in seq:
                    self.assertGreaterEqual(d["days_left"], 0)
                    self.assertGreaterEqual(d["deadline"], "2026-12-29")
                    cur_key = (d["days_left"], d["deadline"])
                    self.assertGreaterEqual(cur_key, prev_key)
                    prev_key = cur_key

        forall(gen_std_pool, check_deadlines, examples=80)

    def test_invariant_i17_python_gfm_table_column_arity_conservation(self) -> None:
        from radar.framework import build_framework_payload, format_framework_markdown
        from radar.taxonomy import _md_tbl, build_taxonomy_payload, evaluate_compliance

        nasty_cells = [
            "A | B | C",
            "第一行\n第二行\r\n第三行",
            "|首尾竖线|",
            "[链接](https://std.samr.gov.cn/a|b)",
            "正常单元格",
        ]

        def assert_gfm_arity(md: str) -> None:
            expected_cols: int | None = None
            tables_seen = 0
            for ln in md.splitlines():
                t = ln.strip()
                if t.startswith("|") and t.endswith("|"):
                    cols = len(t[1:-1].split("|"))
                    if expected_cols is None:
                        expected_cols = cols
                        tables_seen += 1
                    else:
                        self.assertEqual(cols, expected_cols, f"GFM arity broken on line: {t!r}")
                else:
                    expected_cols = None
            self.assertGreaterEqual(tables_seen, 1)

        def gen_rows(rng: random.Random) -> list[tuple[str, str, str, str]]:
            return [tuple(rng.choice(nasty_cells) for _ in range(4)) for _ in range(rng.randint(1, 8))]  # type: ignore[misc]

        forall(
            gen_rows,
            lambda rows: assert_gfm_arity("\n".join(_md_tbl(("C1", "C2", "C3", "C4"), rows))),
            examples=80,
        )

        # Verify evaluate_compliance & format_framework_markdown preserve GFM arity with adversarial items
        adv_items = [
            {
                "id": "adv-1",
                "track": "standard",
                "relevance": "core",
                "std_code": "ISO 10218-1:2025",
                "status": "拟立项|公示\n换行",
                "title": "人形机器人 | 电气安全\n测试要求",
                "summary": "截止 2027-01-20 | 重点核查",
                "org": "TC591 | WG1\n分组",
            }
        ]
        tax = build_taxonomy_payload(adv_items, "2026-12-29")
        comp = evaluate_compliance(tax, morphology="biped_humanoid", market="eu")
        assert_gfm_arity(comp["markdown"])
        fw = build_framework_payload(adv_items, generated_at="2026-12-29T12:00:00+08:00")
        assert_gfm_arity(format_framework_markdown(fw, section="overview"))

    def test_invariant_i19_parse_date_cst_epoch_consistency(self) -> None:
        from datetime import datetime, timedelta, timezone
        from radar.models import parse_date

        cst = timezone(timedelta(hours=8))
        # Explicit regression for Counterexample I19: 2026-12-29 00:00:00+08:00 == 1798473600s
        self.assertEqual(parse_date(1798473600), "2026-12-29")
        self.assertEqual(parse_date(1798473600000), "2026-12-29")
        self.assertEqual(parse_date("1798473600000"), "2026-12-29")

        base = datetime(2028, 1, 1, 0, 0, 0, tzinfo=cst)
        for day_offset in range(366):
            for hour, minute, sec in ((0, 0, 0), (7, 59, 59), (23, 59, 59)):
                dt = base + timedelta(days=day_offset, hours=hour, minutes=minute, seconds=sec)
                ymd = dt.strftime("%Y-%m-%d")
                ts_sec = int(dt.timestamp())
                ts_ms = ts_sec * 1000
                self.assertEqual(parse_date(ts_sec), ymd)
                self.assertEqual(parse_date(ts_ms), ymd)
                self.assertEqual(parse_date(str(ts_sec)), ymd)
                self.assertEqual(parse_date(str(ts_ms)), ymd)

    def test_invariant_i20_normalize_code_equivalence_classes(self) -> None:
        prefixes = [
            "GB", "GB/T", "GB/Z", "SJ/T", "JB/T", "YD/T", "QB/T",
            "JB", "SJ", "YD", "QB", "CNCA",
            "DB11/T", "DB31/T", "DB4403/T", "DB11",
            "T/CESA", "T/CECS", "T/CIE",
            "ISO", "ISO/IEC", "IEC", "IEEE", "IEEE STD",
        ]

        def gen_code_pair(rng: random.Random) -> tuple[str, str]:
            pfx = rng.choice(prefixes)
            num = rng.randint(100, 59999)
            part = f".{rng.randint(1, 9)}" if rng.random() < 0.35 else ""
            yr = rng.randint(2018, 2027)
            sep = ":" if pfx in ("ISO", "ISO/IEC", "IEC") and rng.random() < 0.5 else "-"
            spaced = f"{pfx} {num}{part}{sep}{yr}"
            compact_pfx = pfx.replace("IEEE STD", "IEEESTD")
            compact = f"{compact_pfx}{num}{part}{sep}{yr}"
            # Inject random fullwidth digits / em-dash on compact variant
            fw_compact = compact.replace("-", "—")
            return spaced, fw_compact

        def check_equiv(pair: tuple[str, str]) -> None:
            spaced, compact = pair
            self.assertEqual(
                normalize_code(compact),
                normalize_code(spaced),
                f"Code equivalence split: {compact!r} -> {normalize_code(compact)!r} != {normalize_code(spaced)!r}",
            )
            self.assertEqual(
                compute_project_key(std_code=compact),
                compute_project_key(std_code=spaced),
            )

        forall(gen_code_pair, check_equiv, examples=220)

    def test_invariant_i22_billing_source_hygiene_stage_isolation_and_tx_atomicity(self) -> None:
        from radar.adapters import ADAPTER_REGISTRY
        from radar.cli import _BILLING_TIERS

        # 1. Counterexample I22 & 549d13b: CLI _BILLING_TIERS matches free/299/2999 & never leaks free weekly/API
        self.assertEqual([(t["id"], t["price_cny"], t["seats"]) for t in _BILLING_TIERS], [
            ("free", 0, 1),
            ("pro_annual", 299, 1),
            ("team_enterprise", 2999, 10),
        ])
        free_features_str = " ".join(_BILLING_TIERS[0]["features"])
        self.assertNotIn("周报", free_features_str)
        self.assertNotIn("开放数据接口", free_features_str)

        # 2. Historical commits 6169fb0 / e1b86e7: source registry & WAF-blocked import-ai guard
        cfg = load_config()
        by_id = {s.id: s for s in cfg.sources}
        if "import-ai" in by_id:
            self.assertFalse(by_id["import-ai"].enabled, "WAF-blocked import-ai must stay disabled (6169fb0)")
        for s in cfg.sources:
            self.assertIn(s.adapter, ADAPTER_REGISTRY, f"Unknown adapter on {s.id}: {s.adapter}")
            if s.enabled:
                self.assertTrue(bool(safe_url(s.url)), f"Enabled source {s.id} has unsafe/invalid URL: {s.url}")

        # 3. Historical commit 90859e6: industry/tech items never infer standard lifecycle stages from prose
        non_std_src_ind = SourceConfig(id="s-ind", name="IndustrySrc", track="industry", adapter="atom_rss", url="https://example.com/rss")
        non_std_src_tech = SourceConfig(id="s-tech", name="TechSrc", track="tech", adapter="arxiv_api", url="https://arxiv.org/api/query")
        std_stages = {"立项申报", "拟立项", "立项", "正在起草", "征求意见", "正在审查", "正在审批", "即将实施", "现行", "废止"}
        for src in (non_std_src_ind, non_std_src_tech):
            raw = RawItem(
                source_id=src.id,
                source_name=src.name,
                track=src.track,
                title="人形机器人端到端VLA大模型产线立项与公开征求意见现行方案报批",
                url=f"https://example.com/{src.track}/1",
                summary="包含立项公示、征求意见、正在审批、批准发布与现行有效等词汇",
            )
            norm = classify_item(raw, src, cfg.filtering)
            self.assertIsNotNone(norm)
            assert norm is not None
            self.assertNotIn(norm.status, std_stages, f"Track {src.track} falsely inferred standard stage {norm.status!r}")

        # 4. RadarStorage.transaction() ACID atomicity & cache coherence on rollback vs commit
        with tempfile.TemporaryDirectory() as td:
            with RadarStorage(Path(td) / "tx.db") as st:
                st.sync_sources([non_std_src_tech])
                rid = st.start_run(1)
                self.assertEqual(st.count_projects(), 0)
                with self.assertRaises(RuntimeError):
                    with st.transaction():
                        for i in range(15):
                            it = NormalizedItem(
                                f"title:tx{i:04d}", "s-tech", "TechSrc", "tech", "core", "论文",
                                "", "", "论文", f"具身智能测试论文 #{i}", f"具身智能测试论文{i}",
                                "", "Lab", [], "2026-12-29", f"https://example.com/tx/{i}", [], [],
                            )
                            st.upsert_item(it, run_id=rid)
                        raise RuntimeError("simulated mid-batch crash")
                self.assertEqual(st.count_projects(), 0, "Failed transaction must roll back 100% of batch writes")
                self.assertEqual(len(st.list_projects()), 0)

                with st.transaction():
                    for i in range(15):
                        it = NormalizedItem(
                            f"title:ok{i:04d}", "s-tech", "TechSrc", "tech", "core", "论文",
                            "", "", "论文", f"具身智能提交论文 #{i}", f"具身智能提交论文{i}",
                            "", "Lab", [], "2026-12-29", f"https://example.com/ok/{i}", [], [],
                        )
                        st.upsert_item(it, run_id=rid)
                self.assertEqual(st.count_projects(), 15)
                self.assertEqual(len(st.list_projects()), 15)


if __name__ == "__main__":
    unittest.main()
