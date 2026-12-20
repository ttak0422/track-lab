#!/usr/bin/env python3
"""Check the package layout OpenSkills creates, without network or a real HOME."""
import json
import re
import shutil
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
skills = sorted((root / 'plugins').glob('*/skills/*/SKILL.md'))
assert skills, 'no skills found'
names = [p.parent.name for p in skills]
assert len(names) == len(set(names)), 'duplicate skill names collide during install'

# A copied plugin must work with Track's document CLI. Search --query,
# ordinary Markdown checkboxes and activity by date remain supported.
retired = re.compile(
    r'\btrack[ \t]+(?:--vault[ \t]+\S+[ \t]+)?'
    r'(?:task|tasks|toggle|timeline|query|gen|event|babel|agent)\b'
    r'|\btrack[ \t]+(?:agenda\b[^\n`]*--mode[= ]planning|graph\b[^\n`]*--orphans)'
    r'|```(?:track-query|taskboard)\b'
)
for path in (root / 'plugins').rglob('*'):
    if path.suffix in {'.md', '.yaml', '.json', '.js'} and path.is_file():
        match = retired.search(path.read_text())
        assert not match, f'{path}: unsupported Track feature {match[0]}'

# These literals demonstrate syntax, not links to bundled resources.
example_links = {
    "note/skills/track-markdown/SKILL.md": {"../assets/file.png", "../assets/file.mp3", "url"},
    "note/skills/track-markdown/references/ARCHITECTURE.md": {"../assets/orders.c4"},
    "note/skills/track-markdown/references/DRAWING.md": {"url"},
    "note/skills/track-markdown/references/EMBEDS.md": {
        "src", "../assets/logo.png", "../assets/demo.html", "../assets/map.html",
    },
    "note/skills/track-report/SKILL.md": {"URL", "<url>"},
    "note/skills/track-tool/SKILL.md": {"../assets/<tool>.html"},
}

claude_marketplace = json.loads((root / '.claude-plugin/marketplace.json').read_text())
codex_marketplace = json.loads((root / '.agents/plugins/marketplace.json').read_text())
plugin_names = {skill.parents[2].name for skill in skills}
for marketplace in (claude_marketplace, codex_marketplace):
    assert sorted(entry['name'] for entry in marketplace['plugins']) == sorted(plugin_names)
for name in sorted(plugin_names):
    plugin = root / 'plugins' / name
    readme = (plugin / 'README.md').read_text()
    listed = re.findall(r'^\|\s*\[([a-z0-9-]+)\]\(skills/\1/SKILL\.md\)', readme, re.M)
    expected = [p.parent.name for p in skills if p.parents[2] == plugin]
    assert sorted(listed) == sorted(expected), f'{name}: README skill table differs from package'
    claude = json.loads((plugin / '.claude-plugin/plugin.json').read_text())
    codex = json.loads((plugin / '.codex-plugin/plugin.json').read_text())
    claude_entry = next(entry for entry in claude_marketplace['plugins'] if entry['name'] == name)
    codex_entry = next(entry for entry in codex_marketplace['plugins'] if entry['name'] == name)
    assert claude['name'] == codex['name'] == name
    assert claude_entry['source'] == codex_entry['source']['path'] == f'./plugins/{name}'
    assert claude_entry['version'] == claude['version'] == codex['version'], name
    assert claude_entry['skills'] == claude['skills'] == codex['skills'] == './skills/'
    prompts = codex['interface']['defaultPrompt']
    assert 1 <= len(prompts) <= 3, f'{name}: expected one to three default prompts'
    for prompt in prompts:
        for skill_name in re.findall(r'\$([a-z0-9-]+)', prompt):
            assert (plugin / 'skills' / skill_name / 'SKILL.md').is_file(), prompt

with tempfile.TemporaryDirectory() as tmp:
    target = Path(tmp) / '.agent' / 'skills'
    target.mkdir(parents=True)
    for skill in skills:
        # OpenSkills 1.5.0 copies each skill root recursively with dereference=true.
        shutil.copytree(skill.parent, target / skill.parent.name, symlinks=False)
    for skill in skills:
        installed = target / skill.parent.name / 'SKILL.md'
        assert installed.read_bytes() == skill.read_bytes(), skill
        for markdown in installed.parent.rglob('*.md'):
            source_md = skill.parent / markdown.relative_to(installed.parent)
            for path in re.findall(r'\]\(([^)#]+)(?:#[^)]*)?\)', markdown.read_text()):
                if path.startswith(('http:', 'https:', 'mailto:', '#')):
                    continue
                relative_source = source_md.relative_to(root / 'plugins').as_posix()
                assert not path.startswith(('file:', '/')), f'{relative_source}: nonportable local link {path}'
                if path in example_links.get(relative_source, ()):
                    continue
                assert (source_md.parent / path).exists(), f'{relative_source}: missing source link {path}'
                resolved = (markdown.parent / path).resolve()
                assert resolved.is_relative_to(target.resolve()), f'{relative_source}: escapes installed skills: {path}'
                assert resolved.exists(), f'{relative_source}: missing installed link {path}'
        name = skill.parent.name
        if (skill.parent / 'agents/openai.yaml').is_file():
            metadata = installed.parent / 'agents/openai.yaml'
            assert f'${name}' in metadata.read_text(), f'{name}: missing client prompt'
    for skill in (root / 'plugins/task/skills').glob('*/SKILL.md'):
        bundled = target / skill.parent.name / 'references/runtime.md'
        assert bundled.read_bytes() == (root / 'plugins/task/references/runtime.md').read_bytes()
print(f'OpenSkills copied layout: {len(skills)} skills, relative Markdown links and task runtime OK')
