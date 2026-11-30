#!/usr/bin/env node
// Advisory checker for Japanese technical documents written in Markdown.
// Part of the tech-writing-ja skill. Zero external dependencies (Node.js 18+). Never modifies files.
//
// Usage:
//   node check-tech-writing.mjs <file-or-dir> [...] [options]
// Options:
//   --max-details N      how many locations to print per item (default 40)
//   --config PATH        settings JSON (default: nearest .tech-writing-ja.json above the target or the cwd)
//   --acronyms A,B,C     replace the acronym list
//   --acronyms auto      detect upper-case acronyms automatically (ignores acronymsIgnore and a built-in list)
//   --forbid REGEX       a pattern that must not appear in the text (repeatable)
//   --genre blog         technical blog post: lessonTone is not reported, and previewOpen is not
//                        checked in the title and the first section (see references/genres/blog.md)
//   --genre report       report addressed to superiors: keigo (いたします etc.) is not reported
//                        (see references/genres/investigation-report.md section 4)
//   --genre devdocs      developer docs and API reference: the default rules apply as they are
//                        (see references/genres/dev-docs.md section 7)
//   --json               print JSON instead of text
//   --strict             exit code 1 when any item (other than the figTop2 ratio) is found
//
// Every hit is a candidate, not a verdict. A person reads the line and decides.
import fs from 'node:fs';
import path from 'node:path';

const LIST_ACRONYMS = [
  'AD DS', 'AD CS', 'AD LDS', 'DC', 'RODC', 'NC', 'GC', 'PAS', 'DN', 'RDN', 'UPN', 'SPN',
  'SID', 'GUID', 'RID', 'OU', 'DSA', 'ESE', 'USN', 'UTD', 'KCC', 'ISTG', 'DFSR', 'FRS',
  'FSMO', 'PDC', 'LDAP', 'LDAPS', 'CBT', 'RPC', 'EPM', 'SMB', 'DNS', 'KDC', 'TGT', 'TGS',
  'PAC', 'NTLM', 'LSA', 'SAM', 'ACL', 'DACL', 'SACL', 'ACE', 'SDDL', 'MIC', 'UAC', 'GPO',
  'GPC', 'GPT', 'CSE', 'RSoP', 'GPMC', 'GPP', 'WMI', 'SRP', 'CA', 'PKI', 'CRL', 'CDP',
  'AIA', 'OCSP', 'LAPS', 'DSRM', 'IFM', 'VSS', 'BMR', 'gMSA', 'dMSA', 'KDS', 'LVR',
  'WEF', 'SIEM', 'PAW', 'MDI', 'MDM', 'CSP', 'API', 'TLS', 'SSL', 'JWT', 'OIDC', 'SAML',
  'RBAC', 'VPC', 'CDN', 'SLA', 'SLO', 'RPO', 'RTO', 'CI/CD', 'IaC', 'KMS', 'HSM'
];
// Upper-case words that readers know or that are names rather than abbreviations (used by --acronyms auto).
const AUTO_IGNORE = [
  'OS', 'PC', 'ID', 'IT', 'AI', 'URL', 'URI', 'PDF', 'CPU', 'GPU', 'RAM', 'USB', 'HTML', 'CSS',
  'JSON', 'XML', 'YAML', 'CSV', 'HTTP', 'HTTPS', 'IP', 'TCP', 'UDP', 'GUI', 'CLI', 'UI', 'OK', 'NG',
  'FAQ', 'Q', 'A', 'PS', 'MB', 'GB', 'TB', 'KB', 'MS', 'UTC', 'JST', 'ISO', 'GMT', 'TODO', 'README',
  'ASCII', 'UTF', 'BOM', 'CRLF', 'LF', 'NOTE', 'TIP', 'WARNING', 'IMPORTANT', 'CAUTION',
  'PNG', 'JPEG', 'JPG', 'SVG', 'GIF', 'ZIP', 'MP4', 'PPTX', 'DOCX', 'XLSX'
];

const args = process.argv.slice(2);
const targets = [];
const opt = { maxDetails: 40, config: null, acronyms: null, forbid: [], json: false, strict: false, genre: null };
for (let i = 0; i < args.length; i++) {
  const a = args[i];
  if (a === '--max-details' && args[i + 1]) opt.maxDetails = Number(args[++i]) || 40;
  else if (a === '--config' && args[i + 1]) opt.config = args[++i];
  else if (a === '--acronyms' && args[i + 1]) opt.acronyms = args[++i];
  else if (a === '--forbid' && args[i + 1]) opt.forbid.push(args[++i]);
  else if (a === '--genre' && args[i + 1]) opt.genre = args[++i];
  else if (a === '--json') opt.json = true;
  else if (a === '--strict') opt.strict = true;
  else if (a === '-h' || a === '--help') { targets.length = 0; break; }
  else if (!a.startsWith('--')) targets.push(a);
}
if (!targets.length) {
  console.log('Usage: node check-tech-writing.mjs <file-or-dir> [...] [--max-details 40] [--config PATH] [--acronyms A,B|auto] [--forbid REGEX] [--genre blog|report|devdocs] [--json] [--strict]');
  process.exit(0);
}

function findConfig(start) {
  let dir = path.resolve(start);
  if (fs.existsSync(dir) && fs.statSync(dir).isFile()) dir = path.dirname(dir);
  for (;;) {
    const p = path.join(dir, '.tech-writing-ja.json');
    if (fs.existsSync(p)) return p;
    const up = path.dirname(dir);
    if (up === dir) return null;
    dir = up;
  }
}
const cfgPath = opt.config ?? findConfig(targets[0]) ?? findConfig(process.cwd());
let cfg = {};
if (cfgPath) {
  try { cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8').replace(/^﻿/, '')); }
  catch (e) { console.error(`config ignored (${cfgPath}): ${e.message}`); cfg = {}; }
}

const autoAcronyms = (opt.acronyms ?? cfg.acronymMode) === 'auto';
let acronyms = [];
if (!autoAcronyms) {
  if (opt.acronyms) acronyms = opt.acronyms.split(',').map(s => s.trim()).filter(Boolean);
  else if (Array.isArray(cfg.acronyms) && cfg.acronyms.length) acronyms = cfg.acronyms;
  else acronyms = LIST_ACRONYMS.slice();
  for (const a of cfg.acronymsAdd ?? []) if (!acronyms.includes(a)) acronyms.push(a);
}
const ignore = new Set([...(cfg.acronymsIgnore ?? []), ...(autoAcronyms ? AUTO_IGNORE : [])]);
acronyms = acronyms.filter(a => !ignore.has(a));

const FIG = cfg.figurePrefix ?? '図';
const SCR = cfg.screenPrefix ?? '画面';
const REFS = new RegExp(`^##\\s+(?:${cfg.referencesHeading ?? '参考資料|参考文献|References'})\\s*$`, 'i');
const TOC = new RegExp(`^(?:\\*\\*)?(?:${cfg.tocHeading ?? '目次'})(?:\\*\\*)?$|^#{2,3}\\s+(?:${cfg.tocHeading ?? '目次'})\\s*$`);
const LONG = Number(cfg.longSentence) || 150;
const BLOG = (opt.genre ?? cfg.genre) === 'blog';
// a report addressed to superiors uses humble forms (いたします); keigo is not a candidate there
const REPORT = (opt.genre ?? cfg.genre) === 'report';
const forbidden = [...(cfg.forbidden ?? []), ...opt.forbid].map(s => {
  try { return new RegExp(s, 'i'); } catch { console.error(`bad --forbid/forbidden pattern ignored: ${s}`); return null; }
}).filter(Boolean);

const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const RULES = {
  // AI-to-requester replies and safety excuses
  requesterReply: /読み取りだけで[、，]?状態は変えません|状態は変えません|読み取り専用です|設定や状態は変更しません|変更は行いません|を確認しました（読み取り/,
  // "the official document says ..." reporting tone
  thirdPartySource: /(?:公式資料(?:は|では|によれば|に示されて)|公開資料(?:は|では|によれば))/,
  // editorial excuses and out-of-scope notes
  editorialExcuse: /本書では値を設定しません|本書で[^。]{0,25}に触れるのは|本書の範囲外|本稿の範囲外|割愛し(?:ます|ました)|ここでは触れ(?:ません|ず)|未確認」とだけ書/,
  // production / lab / capture background
  labBehindScenes: /使い捨て(?:の)?(?:フォレスト|環境)|撮影環境では|撮影の都合|降格済みのため|例の環境では|画面の環境では|この環境では|検証ラボ/,
  // describing a figure by layout, colour or reading direction
  metaFigure: /左から右|上から下|折り返して|上段|下段|中段|左列|中央列|右列|左端|右端|注のとおり|下の注|右上の注|左下の注|右下の注|帯の長さ|帯が細く|緑の|赤い|紫の|橙の|青の|灰色の|黄色の|破線|点線|楕円|外枠|行名|太い矢印|太い線|細い線|枠の中/,
  // disclaimers about what a figure does not show (principle 4)
  figDisclaimer: /描いていません|描いてい(?:ない|ません)|省いています|省略しています|図には[^。]*(?:ありません|いません)|この図は[^。]*だけを(?:描|示)/,
  // preview / reading-advice openings (principle 1); checked on the first sentence after a heading
  // a paragraph that starts with a bare label and a full stop or colon ("**結論。** ...", "目的。...", "結論：...")
  // the label ends in a kanji, katakana or alphanumeric character (not a predicate such as です), then 。
  runInLabel: /^(?:\*\*)?[^\s。、：:*「」（）()]{0,9}[一-龥ァ-ヶーA-Za-z0-9](?:\*\*)?。(?:\*\*)?\s*\S/,
  previewOpen: /^(?:ここでは|この節では|本節では|この章では|本章では|以下では)|(?:を|について)(?:説明|整理|紹介|解説)します。$|見ていきます|確かめておきます|押さえておくと/,
  // policy-only sentences (principle 5)
  declareOnly: /(?:を|は)(?:区別します|分けて考えます|分けて扱います)。|とみなしません。/,
  // sentences that only say where something is explained ("詳しくは 3.2 節で説明します。", "後述します。");
  // see references/principles/document-structure.md section 6. Links are reduced to their text before the test.
  navOnly: /(?:節|章|部|付録)(?:で|に|において)(?:詳しく|あらためて|改めて|まとめて)?(?:扱います|説明します|解説します|取り上げます|述べます|触れます|整理します)。|後述します。|後で(?:説明|述べ|扱い|触れ)ます。/,
  // honorific / teaching tone in a technical text
  keigo: /いたします|させていただ|でございます/,
  lessonTone: /ましょう|てみてください|ですね。|ますね。/,
  // acronym expansion in full-width square brackets (［NTLM］); UI labels in ［…］ are not matched
  bracketExpansion: /(?<=[^\s>、。（(［\]])［[A-Z][A-Z0-9/-]{1,9}］/,
  // literal translations
  unnaturalWords: /工具|模型|不可用|支持される|政策|前景|端点/,
  negationPieces: /(?:ではありません|とは限りません|保証しません|保証するものではありません|意味しません|示しません|表しません)/g,
  staleBareScreen: new RegExp(`\\[${esc(SCR)}(\\d+)-(\\d+)([a-z]?)\\]\\([^)]+\\)([と〜～・、])(\\d+)-(\\d+)([a-z]?)`, 'g')
};
const TOU_OK = new Set(['同', '平', '均', '対', '上', '高', '初', '中', '優', '劣', '一', '二', '三', '特', '何', '彼', '冪', '相', '次', '親']);
const PROSE_SKIP = /^(#|\||>|!\[|<a |<\/?(?:div|details|summary|p|img|br)|\*\*|\s*[-*+] |\s*\d+\. |```|~~~)/;

function collect(entry) {
  const full = path.resolve(entry);
  if (!fs.existsSync(full)) return [];
  const st = fs.statSync(full);
  if (st.isFile()) return /\.(md|markdown)$/i.test(full) ? [full] : [];
  const out = [];
  for (const name of fs.readdirSync(full).sort()) {
    if (name.startsWith('.') || name === 'node_modules') continue;
    out.push(...collect(path.join(full, name)));
  }
  return out;
}
const files = [...new Set(targets.flatMap(collect))];
if (!files.length) { console.log('No Markdown files found.'); process.exit(0); }

const KEYS = ['requesterReply', 'thirdPartySource', 'editorialExcuse', 'labBehindScenes', 'metaFigure',
  'figDisclaimer', 'previewOpen', 'runInLabel', 'declareOnly', 'navOnly', 'keigo', 'lessonTone', 'bracketExpansion', 'touUsage',
  'neg3x', 'mono4x', 'longSentence', 'memoEng', 'staleRef', 'unnatural', 'forbidden'];
const grand = Object.fromEntries([...KEYS, 'unexpandedAcronyms', 'styleMixFiles', 'figTotal', 'figTop2'].map(k => [k, 0]));
const report = [];

function sentences(text) {
  return text.split(/(?<=[。！？])/).map(s => s.trim()).filter(s => s.length > 0);
}

for (const file of files) {
  const raw = fs.readFileSync(file, 'utf8').replace(/^﻿/, '');
  const lines = raw.split(/\r?\n/);
  const hits = Object.fromEntries(KEYS.map(k => [k, []]));
  let figTotal = 0, figTop2 = 0, politeLines = 0, plainLines = 0;

  // ---- first-occurrence acronyms (TOC and references excluded, H1 title excluded)
  const tocStart = lines.findIndex(l => TOC.test(l.trim()));
  const firstH2 = lines.findIndex((l, i) => i > tocStart && /^##\s+/.test(l));
  const refStart = lines.findIndex(l => REFS.test(l));
  const keep = [];
  let fence = false;
  for (let i = 0; i < lines.length; i++) {
    if (refStart >= 0 && i >= refStart) break;
    const l = lines[i];
    if (/^\s*(`{3,}|~{3,})/.test(l)) { fence = !fence; keep.push(''); continue; }
    if (fence || /^#\s+/.test(l) || (tocStart >= 0 && firstH2 > tocStart && i >= tocStart && i < firstH2)) { keep.push(''); continue; }
    keep.push(l.replace(/`[^`]*`/g, ' ').replace(/<[^>]+>/g, ' ').replace(/!?\[([^\]]*)\]\([^)]+\)/g, '$1').replace(/https?:\/\/\S+/g, ' '));
  }
  const body = keep.join('\n');
  const lineAt = idx => body.slice(0, idx).split('\n').length;
  let list = acronyms;
  if (autoAcronyms) {
    const found = new Set();
    // all-caps words of 2-6 letters; Roman numerals, host-like names (DC01) and CamelCase names (GitHub) are skipped
    for (const m of body.matchAll(/(?<![A-Za-z0-9_./\-])([A-Z]{2,6})(?![A-Za-z0-9_-])/g)) {
      const w = m[1];
      if (!/^[IVXLCDM]+$/.test(w) && !ignore.has(w)) found.add(w);
    }
    list = [...found];
  }
  const unexpanded = [];
  for (const ab of list) {
    const e = esc(ab).replace(/ /g, '\\s+');
    const m = body.match(new RegExp(`(?<![A-Za-z0-9_.-])${e}(?![A-Za-z0-9_-])`));
    if (!m) continue;
    const around = body.slice(Math.max(0, m.index - 70), m.index + ab.length + 60);
    if (!new RegExp(`[（(][^）)]{0,45}${e}[）)]|${e}[（(][^）)]{2,60}[）)]`).test(around)) unexpanded.push(`${ab}@L${lineAt(m.index)}`);
  }

  // ---- line rules
  let inFence = false, inRefs = false, expectFigPara = false, afterHeading = false, headings = 0;
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i];
    if (/^\s*(`{3,}|~{3,})/.test(l)) { inFence = !inFence; continue; }
    if (inFence) continue;
    if (REFS.test(l)) { inRefs = true; continue; }
    if (inRefs) continue;
    const L = `L${i + 1}`;
    const noCode = l.replace(/`[^`]*`/g, '');

    for (const rx of forbidden) if (rx.test(l)) hits.forbidden.push(L);

    if (/^#{1,6}\s/.test(l)) { afterHeading = true; headings++; continue; }
    if (new RegExp(`^\\*\\*${esc(FIG)}\\d+(?:-\\d+)?[a-z]?\\*\\*`).test(l) || new RegExp(`^!\\[${esc(FIG)}\\d`).test(l)) { expectFigPara = true; continue; }

    if (RULES.requesterReply.test(noCode)) hits.requesterReply.push(L);
    if (RULES.thirdPartySource.test(noCode)) hits.thirdPartySource.push(L);
    if (RULES.editorialExcuse.test(noCode)) hits.editorialExcuse.push(L);
    if (i > 10 && RULES.labBehindScenes.test(noCode)) hits.labBehindScenes.push(L);
    if (RULES.unnaturalWords.test(noCode)) hits.unnatural.push(L);
    if (RULES.figDisclaimer.test(noCode)) hits.figDisclaimer.push(L);
    if (RULES.bracketExpansion.test(noCode)) hits.bracketExpansion.push(L);
    for (const sm of l.matchAll(RULES.staleBareScreen)) {
      if (sm[1] !== sm[5] || sm[2] !== sm[6]) hits.staleRef.push(`${L}:${sm[0]}`);
    }
    if (l.startsWith('|') && /[ぁ-んァ-ヶ一-龥][a-z]{4,}\s+[a-z]{3,}|(?<![A-Za-z])[a-z]{4,}\s+[a-z]{3,}(?:ではない|を分ける|を混ぜない)/.test(noCode)) hits.memoEng.push(L);

    const trimmed = l.trim();
    if (!trimmed) continue;
    if (!/^(?:\||>|!\[|<|```|~~~|\s*[-*+] |\s*\d+\. )/.test(l) && RULES.runInLabel.test(noCode.trim())) hits.runInLabel.push(L);
    const isProse = !PROSE_SKIP.test(l);
    const isListOrQuote = /^\s*(?:[-*+] |\d+\. |> )/.test(l);
    if (!isProse && !isListOrQuote) { if (!/^<a /.test(l)) afterHeading = false; continue; }
    const text = noCode.replace(/^\s*(?:[-*+] |\d+\. |> )/, '').replace(/!?\[([^\]]*)\]\([^)]+\)/g, '$1');

    if (!REPORT && RULES.keigo.test(text)) hits.keigo.push(L);
    if (!BLOG && RULES.lessonTone.test(text)) hits.lessonTone.push(L);
    if (RULES.declareOnly.test(text)) hits.declareOnly.push(L);
    if (RULES.navOnly.test(text)) hits.navOnly.push(L);
    for (const m of text.matchAll(/(.)等(?=[、。のをがはにでもと）\s]|$)/g)) {
      if (!TOU_OK.has(m[1])) { hits.touUsage.push(L); break; }
    }

    if (isProse) {
      if (afterHeading && !(BLOG && headings <= 2)) {
        const first = sentences(text)[0] ?? '';
        if (RULES.previewOpen.test(first)) hits.previewOpen.push(L);
      }
      afterHeading = false;
      if (expectFigPara) {
        figTotal++;
        if (RULES.metaFigure.test(noCode)) hits.metaFigure.push(L);
        if (new RegExp(`^(?:\\[${esc(FIG)}\\d+(?:-\\d+)?\\]\\([^)]+\\)|${esc(FIG)}\\d+(?:-\\d+)?)(?:のとおり|のように)`).test(l)) figTop2++;
        expectFigPara = false;
      }
      if ((l.match(RULES.negationPieces) || []).length >= 3) hits.neg3x.push(L);
      const sents = sentences(text).filter(s => s.length > 5);
      if (sents.length >= 4) {
        const ends = sents.map(s => (s.match(/(?:確認できます|確認します|わかります|分かります|示します|説明します|なります|できます|します|ます|です)。$/) || [''])[0]);
        for (let k = 0; k <= ends.length - 4; k++) {
          if (ends[k] && ends[k] === ends[k + 1] && ends[k] === ends[k + 2] && ends[k] === ends[k + 3]) { hits.mono4x.push(`${L}(${ends[k]})`); break; }
        }
      }
      for (const s of sents) if (s.length > LONG) { hits.longSentence.push(`${L}(${s.length})`); break; }
      if (/(?:です|ます|ません|ました|でした|ください|でしょうか)。$/.test(trimmed)) politeLines++;
      else if (/(?:である|だった|ではない|できない|ならない|していない|しない|ある|いる|なる|する|持つ|動く|決まる|変わる)。$/.test(trimmed)) plainLines++;
    } else {
      afterHeading = false;
    }
  }

  const styleMix = politeLines >= 3 && plainLines >= 3;
  for (const k of KEYS) grand[k] += hits[k].length;
  grand.unexpandedAcronyms += unexpanded.length;
  grand.figTotal += figTotal;
  grand.figTop2 += figTop2;
  if (styleMix) grand.styleMixFiles++;

  const label = path.relative(process.cwd(), file) || path.basename(file);
  const entry = { file: label, items: {}, figTop2: `${figTop2}/${figTotal}` };
  for (const k of KEYS) if (hits[k].length) entry.items[k] = hits[k];
  if (unexpanded.length) entry.items.unexpandedAcronyms = unexpanded;
  if (styleMix) entry.items.styleMix = [`polite=${politeLines}`, `plain=${plainLines}`];
  if (figTotal >= 4 && figTop2 / figTotal > 0.5) entry.figTop2High = true;
  report.push(entry);
}

const pct = grand.figTotal ? Math.round(grand.figTop2 * 100 / grand.figTotal) : 0;
const found = KEYS.some(k => grand[k]) || grand.unexpandedAcronyms || grand.styleMixFiles;
if (opt.json) {
  console.log(JSON.stringify({ config: cfgPath, acronymMode: autoAcronyms ? 'auto' : 'list', files: report, summary: { ...grand, figTop2Percent: pct } }, null, 2));
} else {
  if (cfgPath) console.log(`config: ${cfgPath}`);
  for (const e of report) {
    const parts = Object.entries(e.items).map(([k, arr]) => `${k}=${arr.length}[${arr.slice(0, opt.maxDetails).join(',')}${arr.length > opt.maxDetails ? ',…' : ''}]`);
    if (e.figTop2High) parts.push(`figTop2High=${e.figTop2}`);
    if (parts.length) console.log(`${e.file}: ${parts.join(' | ')}`);
    else if (report.length <= 20) console.log(`${e.file}: CLEAN`);
  }
  const sum = KEYS.map(k => `${k}=${grand[k]}`).join(', ');
  console.log(`\nSUMMARY (${files.length} files, acronyms: ${autoAcronyms ? 'auto' : 'list'}): ${sum}, unexpandedAcronyms=${grand.unexpandedAcronyms}, styleMixFiles=${grand.styleMixFiles}, figTop2=${grand.figTop2}/${grand.figTotal}(${pct}%)`);
  console.log('Every item is a candidate. Read each line before changing it.');
}
process.exit(opt.strict && found ? 1 : 0);
