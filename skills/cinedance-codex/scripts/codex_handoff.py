#!/usr/bin/env python3
"""File-first, session-isolated codex exec wrapper for CineDance Studio.

    python3 -I codex_handoff.py compile <project_dir> <clip_id> [--model MODEL] [--plugin-root DIR]
                                       [--sandbox workspace-write] [--dry-run]
    python3 -I codex_handoff.py review  <project_dir> [--clips IDS] [--fault TEXT] [--model MODEL]
                                       [--plugin-root DIR] [--dry-run]

Standard library only.
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PLUGIN_ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))


def strip_frontmatter(text):
    """Remove leading YAML frontmatter block if present."""
    if text.startswith('---\n'):
        m = re.match(r'^---\n.*?\n---\n+', text, re.S)
        if m:
            return text[m.end():].lstrip('\n')
    return text


def require_project_file(project_dir):
    p = os.path.join(project_dir, '00-project.md')
    if not os.path.isfile(p):
        sys.stderr.write(f'ERROR: missing {p}\nWrite 00-project.md (style anchor, shot ledger, treatment, assets) before handing off to Codex.\n')
        return None
    return p


def build_compile_prompt(project_dir, clip_id, plugin_root):
    proj_md = os.path.join(project_dir, '00-project.md')
    scene_skill = os.path.join(plugin_root, 'skills', 'cinedance-scene', 'SKILL.md')
    acting_skill = os.path.join(plugin_root, 'skills', 'cinedance-acting', 'SKILL.md')
    fight_skill = os.path.join(plugin_root, 'skills', 'cinedance-fight', 'SKILL.md')
    g40 = os.path.join(plugin_root, 'skills', 'cinedance-scene', 'scripts', 'g40.py')
    spec_path = os.path.join(project_dir, f'{clip_id}.json')
    acting_path = os.path.join(project_dir, f'{clip_id}.acting.json')
    return f"""You are the CineDance D3 engine compiler operating on a file-first handoff.

Read these files first:
- Project brief & shot ledger: {proj_md}
- Scene engine guide: {scene_skill}
- Acting guide (read if the clip has dialogue, looks, reactions, or living characters): {acting_skill}
- Fight guide (read if the clip has forceful bodily contact): {fight_skill}

Task for clip `{clip_id}` in `{project_dir}`:
1. Respect the user's design, style anchor, shot ledger, verbatim dialogue, and ending in `00-project.md` verbatim. Never merge, split, drop, or reorder user-authored shots.
2. Create or update `bible.json` (if the project spans multiple clips), `{spec_path}`, and `{acting_path}` (when performance applies, referencing it via `"acting": "{clip_id}.acting.json"`).
3. Run:
   `python3 -I "{g40}" build "{spec_path}"`
4. Fix any blocking ERROR or schema failure (exit 2/3) by editing the spec/acting file and rebuilding. Never hand-edit built files inside `out/`.
5. Do NOT write or update `review.md` in this session (review runs in a separate isolated session).

Final reply (concise):
- Files written/updated
- Build exit status and latest bundle name in `out/`
- Remaining `QUESTION`, `ASSET`, and key `ADVICE` items for the director/user.
"""


def build_review_prompt(project_dir, plugin_root, clips, fault):
    reviewer_md = os.path.join(plugin_root, 'agents', 'director-reviewer.md')
    if os.path.isfile(reviewer_md):
        with open(reviewer_md, encoding='utf-8') as f:
            rubric = strip_frontmatter(f.read()).strip()
    else:
        rubric = 'You are the independent director reviewer for CineDance Studio. Judge strictly and write review.md; never rewrite built prompts.'

    clips_label = clips if clips else 'all'
    fault_line = fault if fault else 'none reported'
    return f"""{rubric}

---

## Invocation Inputs
- **Project folder:** {project_dir}
- **Clips to review:** {clips_label}
- **Plugin root:** {plugin_root}
- **Reported fault from take:** {fault_line}
- **Output file:** {os.path.join(project_dir, 'review.md')}

Remember: this is an isolated, zero-history review session. Read files directly from disk, write `{os.path.join(project_dir, 'review.md')}`, and reply with one line: the verdict and the number of findings.
"""


def build_codex_cmd(project_dir, plugin_root, sandbox, out_file, model):
    cmd = [
        'codex', 'exec',
        '--ephemeral',
        '--skip-git-repo-check',
        '-C', project_dir,
        '--add-dir', plugin_root,
        '-s', sandbox,
        '-o', out_file,
    ]
    if model:
        cmd.extend(['-m', model])
    cmd.append('-')
    return cmd


def main(argv=None):
    ap = argparse.ArgumentParser(description='CineDance dual-model handoff via codex exec')
    sub = ap.add_subparsers(dest='command', required=True)

    pc = sub.add_parser('compile', help='Delegate D3 spec compilation and g40.py build to codex exec')
    pc.add_argument('project_dir', help='Path to CineDance project directory (contains 00-project.md)')
    pc.add_argument('clip_id', help='Clip identifier (e.g. clip01)')
    pc.add_argument('--model', default=None, help='Optional Codex model override (-m)')
    pc.add_argument('--plugin-root', default=DEFAULT_PLUGIN_ROOT, help='Path to cinedance-studio root')
    pc.add_argument('--sandbox', default='workspace-write',
                    choices=['read-only', 'workspace-write', 'danger-full-access'],
                    help='Codex sandbox mode')
    pc.add_argument('--dry-run', action='store_true', help='Print command and prompt as JSON without running codex')

    pr = sub.add_parser('review', help='Delegate isolated zero-history D4 director-reviewer to codex exec')
    pr.add_argument('project_dir', help='Path to CineDance project directory (contains 00-project.md)')
    pr.add_argument('--clips', default=None, help='Comma-separated clip IDs/numbers to review (default: all)')
    pr.add_argument('--fault', default=None, help='Optional fault reported from a generated take')
    pr.add_argument('--model', default=None, help='Optional Codex model override (-m)')
    pr.add_argument('--plugin-root', default=DEFAULT_PLUGIN_ROOT, help='Path to cinedance-studio root')
    pr.add_argument('--dry-run', action='store_true', help='Print command and prompt as JSON without running codex')

    args = ap.parse_args(argv)
    proj = os.path.abspath(args.project_dir)
    plugin_root = os.path.abspath(args.plugin_root)

    if not require_project_file(proj):
        return 2

    out_dir = os.path.join(proj, 'out')
    if args.command == 'compile':
        out_file = os.path.join(out_dir, f'{args.clip_id}.codex-compile.txt')
        prompt = build_compile_prompt(proj, args.clip_id, plugin_root)
        cmd = build_codex_cmd(proj, plugin_root, args.sandbox, out_file, args.model)
    else:
        out_file = os.path.join(out_dir, 'codex-review.txt')
        prompt = build_review_prompt(proj, plugin_root, args.clips, args.fault)
        cmd = build_codex_cmd(proj, plugin_root, 'workspace-write', out_file, args.model)

    if args.dry_run:
        print(json.dumps({'cmd': cmd, 'prompt': prompt}, ensure_ascii=False, indent=2))
        return 0

    os.makedirs(out_dir, exist_ok=True)
    try:
        res = subprocess.run(cmd, input=prompt, text=True)
    except FileNotFoundError:
        sys.stderr.write('ERROR: `codex` CLI not found on PATH. Install @openai/codex first.\n')
        return 127
    return res.returncode


if __name__ == '__main__':
    sys.exit(main())
