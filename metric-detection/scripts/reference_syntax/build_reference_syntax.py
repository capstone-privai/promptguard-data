"""Build metric-detection/infra-config/reference_syntax.json + .md from data/g1..g8.py and hosts.py (deterministic).

usage: python3 metric-detection/scripts/reference_syntax/build_reference_syntax.py
"""
import json, re, sys, importlib
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common
for g in range(1, 9): importlib.import_module(f'data.g{g}')
import hosts
sys.path.insert(0, str(HERE.parent))
import infra_config_catalog as C, infra_config_generic as G
REPO = str(HERE.parents[2])
spec = open(f'{REPO}/infra-config-secret-keys.md').read().splitlines()
order, group_of, cur = [], {}, None
for l in spec:
    if l.startswith('## '): cur = l[3:].strip()
    elif l.startswith('### '): t = l[4:].strip(); order.append(t); group_of[t] = cur
KIND = {'ansible_vault_inline': 'ciphertext', 'pulumi_secure_value': 'ciphertext', 'hiera_eyaml_encrypted': 'ciphertext',
        'jenkins_secret_ciphertext': 'ciphertext', 'travis_secure': 'ciphertext', 'maven_encrypted_password': 'ciphertext',
        'spring_random_value': 'generated'}
KEYBOUND = {'compose_secret_source_env_name', 'compose_secret_source_file', 'docker_creds_store', 'kubeconfig_file_refs',
            'codebuild_parameter_store', 'codebuild_secrets_manager', 'helm_existing_secret_name'}
# host styles per section from the generator catalog
style_secs = {k: [] for k in G.HOSTS}
sec_styles = {}
for i, s in enumerate(C.SECTIONS, 1):
    fmts = sorted({(f['format'] if isinstance(f, dict) else f.format) for f in (s.forms if hasattr(s, 'forms') else s['forms'])})
    st = sorted({G.host_style(i, f) for f in fmts} - {None})
    title = s.title if hasattr(s, 'title') else s['title']
    sec_styles[title] = {'formats': fmts, 'host_styles': st}
    for x in st: style_secs[x].append(title)
by = {s['title']: s for s in common.SECTIONS}
assert set(by) == set(order) and len(order) == 104
out_secs = {}
nsyn = 0; bad = []
def check(x):
    rx = re.compile(x['regex'])
    for f in x['forms']:
        if not rx.fullmatch(f): bad.append((x['id'], f))
    for f in x.get('not_forms', []):
        if rx.fullmatch(f): bad.append((x['id'], 'NOT ' + f))
for no, t in enumerate(order, 1):
    s = by[t]; syn = []
    for x in s['syntaxes']:
        x = dict(x); x['kind'] = KIND.get(x['id'], 'reference')
        if x['id'] in KEYBOUND: x['key_bound'] = True
        check(x); syn.append(x); nsyn += 1
    e = {'section_no': no, 'group': group_of[t], 'generator': sec_styles[t], 'readers': s['readers'], 'syntaxes': syn}
    if s.get('none_reason'): e['none_reason'] = s['none_reason']
    if s.get('none_sources'): e['none_sources'] = s['none_sources']
    if s.get('host_note'): e['host_note'] = s['host_note']
    out_secs[t] = e
extra = {}
for k, x in hosts.EXTRA.items():
    x = dict(x); x['kind'] = 'reference' if k != 'yaml_alias' else 'structural'; check(x); extra[k] = x
host_out = {k: {'format': G.HOSTS[k][0], 'sections': style_secs[k], 'note': hosts.HOST[k][0], 'extra_syntax_ids': hosts.HOST[k][1]} for k in G.HOSTS}
assert set(hosts.HOST) == set(G.HOSTS)
nonref_only = [t for t, e in out_secs.items() if not any(x['kind'] == 'reference' for x in e['syntaxes'])]
meta = {
 'title': 'infra-config reference syntax (value is a reference to a secret held elsewhere)',
 'researched': '2026-11-26', 'spec': 'infra-config-secret-keys.md', 'sections': len(out_secs), 'syntaxes': nsyn,
 'host_styles': len(host_out), 'extra_syntaxes': len(extra),
 'regex_flavor': 'Python re; every form fullmatches its regex, every not_form does not (checked at build time)',
 'fields': {
   'readers': 'programs that commonly read this file type', 'syntaxes[].reader': 'set when the syntax belongs to only one of the readers',
   'kind': 'reference | ciphertext (value is in the file, encrypted) | generated (value made at load time) | structural',
   'key_bound': 'regex only describes the value shape; it is a reference only under the keys in allowed_in',
   'not_forms': 'look-alikes that are NOT this syntax (escapes, other tools)', 'none_reason': 'why the file type has no reference syntax (or only non-reference special forms)',
   'host_note': 'where generator part 2 (infra_config_generic.py) puts generic-key pairs for this section, and whether a reference there is resolved',
   'generator': 'part 1 formats and part 2 host styles of this section (build_infra_config / infra_config_generic.host_style)'},
 'sections_without_reference_syntax': nonref_only,
}
assert not bad, bad
json.dump({'meta': meta, 'sections': out_secs, 'host_styles': host_out, 'host_extra_syntaxes': extra},
          open(f'{REPO}/metric-detection/infra-config/reference_syntax.json', 'w'), ensure_ascii=False, indent=1)
print('ok', len(out_secs), nsyn, len(host_out), len(extra), 'nonref', len(nonref_only))
# ---------- markdown ----------
def code(v): return f'`` {v} ``' if '`' in v else f'`{v}`'
L = ['# 인프라 설정 파일별 "값이 참조인" 문법', '',
     '조사일: 2026-11-26. 공식 문서/업스트림 소스 기준. 대상: infra-config-secret-keys.md의 104개 ### section + 생성기(infra_config_generic.py) host style 36개.',
     '용도: 같은 generic key에 값이 비밀이 아니라 "다른 곳의 비밀을 가리키는 참조"인 함정(gold 아님)을 넣기 위함.',
     '기계용 데이터: reference_syntax.json (form마다 regex, Python re fullmatch로 검사함).',
     '표기: [참조] 참조 문법, [암호문] 값이 파일 안에 암호화돼 있음(참조 아님), [생성] 로드 시 생성되는 값. "key 한정"은 지정 key 아래에서만 참조라는 뜻.',
     '"생성기 위치"는 part 2가 generic pair를 넣는 자리에서 그 참조가 실제로 해석되는지 적은 것.', '']
KTAG = {'reference': '참조', 'ciphertext': '암호문', 'generated': '생성', 'structural': '구조'}
curg = None
for t in order:
    e = out_secs[t]
    if e['group'] != curg:
        curg = e['group']; L += [f'## {curg}', '']
    L.append(f'### {t}')
    L.append('- 읽는 프로그램: ' + ', '.join(e['readers']))
    if e['generator']['host_styles']: L.append('- 생성기 host style: ' + ', '.join(e['generator']['host_styles']))
    else: L.append('- 생성기 host style: 없음 (NO_HOST)')
    if e.get('none_reason'):
        L.append('- 참조 문법 없음: ' + e['none_reason'])
        if e.get('none_sources'): L.append('  - 근거: ' + ' , '.join(e['none_sources']))
    for x in e['syntaxes']:
        tag = KTAG[x['kind']] + (', key 한정' if x.get('key_bound') else '') + (f", {x['reader']}" if x.get('reader') else '')
        L.append(f"- [{tag}] {x['id']}: " + ' / '.join(code(f.replace('\n', '⏎')) for f in x['forms'][:6]) + (' …' if len(x['forms']) > 6 else ''))
        L.append(f"  - 위치: {x['allowed_in']}")
        L.append(f"  - 해석 시점: {x['resolved_when']}. 이름 모양: {x['name_shape']}. 따옴표: {x['quoting']}")
        for p in x['pitfalls']: L.append(f'  - 주의: {p}')
        if x.get('not_forms'): L.append('  - 참조 아님: ' + ' / '.join(code(f) for f in x['not_forms']))
        L.append('  - 출처: ' + ' , '.join(x['sources']))
    if e.get('host_note'): L.append(f"- 생성기 위치: {e['host_note']}")
    L.append('')
L += ['## 생성기 host style (infra_config_generic.py HOSTS)', '']
for k, h in host_out.items():
    L.append(f"### {k} ({h['format']})")
    L.append(f"- {h['note']}")
    L.append('- 쓰는 section: ' + (', '.join(h['sections']) if h['sections'] else '없음'))
    for sid in h['extra_syntax_ids']:
        x = extra[sid]
        L.append(f"- [{KTAG[x['kind']]}] {sid}: " + ' / '.join(code(f) for f in x['forms']))
        for p in x['pitfalls']: L.append(f'  - 주의: {p}')
        L.append('  - 출처: ' + ' , '.join(x['sources']))
    L.append('')
open(f'{REPO}/metric-detection/infra-config/reference_syntax.md', 'w').write('\n'.join(L).rstrip() + '\n')
print('md lines', len(L))
