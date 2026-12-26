"""Generate deterministic, resource-only mod jars. Requires Python 3.11+."""
import json
import sys
import tomllib
import zipfile
from pathlib import Path

# Minecraft, data pack format, loaders (Fabric, Forge, NeoForge)
targets = """
26.4.1 129 AFN
26.4 129 AFN
26.3 121 AFN
26.2 107 AFN
26.1.2 101 AFN
1.21.11 94 AFN
1.21.10 88 AFN
1.21.9 88 AFN
1.21.8 81 AFN
1.21.7 81 AFN
1.21.6 80 AFN
1.21.5 71 AFN
1.21.4 61 AFN
1.21.3 57 AFN
1.21.1 48 AFN
1.20.6 41 AFN
1.20.4 26 AFN
1.20.2 18 AFN
1.20.1 15 AFN
1.19.4 12 AF
1.19.2 10 AF
1.18.2 9 AF
1.16.5 6 A
"""
loaders = dict(A='Fabric', F='Forge', N='NeoForge')
version = '1.1.0'
name = 'Craftable Slimeball'
mod = 'craftable_slimeball'
desc = 'Craft one slimeball from one kelp.'
out = Path('build/libs')
verify = '--verify' in sys.argv
base = 'https://github.com/0304mattidk-source/Craftable-slimeball'
readme = f"""# {name}

<img src="icon.png" width="96" alt="Kelp on a crafting table">

Place **one kelp** anywhere in the crafting grid to get **one slimeball**.
Dried kelp does not work. No extra libraries are required.

## Downloads · {version}

Choose one JAR for your exact game version and loader. Put it in the
`mods` folder. For multiplayer, install it on the server.
The links open the [GitHub release]({base}/releases/tag/v{version}).
A dash means this project does not build that combination.

| Minecraft | Fabric | Forge | NeoForge |
| --- | --- | --- | --- |
"""


def encode(value):
    return json.dumps(value, indent=2) + '\n'


def metadata(mc, loader, fmt):
    if loader == 'Fabric':
        return 'fabric.mod.json', encode(dict(
            schemaVersion=1, id=mod, version=version, name=name,
            description=desc, license='MIT', icon='icon.png',
            environment='*', depends=dict(minecraft='='+mc)))
    neo = loader == 'NeoForge'
    modern = neo and fmt >= 41
    path = 'META-INF/' + ('neoforge.' if modern else '') + 'mods.toml'
    requirement = 'type="required"' if modern else 'mandatory=true'
    return path, f'''modLoader="lowcodefml"
loaderVersion="[1,)"
license="MIT"

[[mods]]
modId="{mod}"
version="{version}"
displayName="{name}"
description="{desc}"
logoFile="icon.png"

[[dependencies.{mod}]]
modId="minecraft"
{requirement}
versionRange="[{mc}]"
ordering="NONE"
side="BOTH"
'''


def build(mc, loader, fmt):
    filename = f'craftable-slimeball-{version}-{loader.lower()}-mc{mc}.jar'
    path = out / filename
    directory = 'recipe' if fmt >= 48 else 'recipes'
    key = 'id' if fmt >= 41 else 'item'
    kelp = 'minecraft:kelp'
    recipe = dict(type='minecraft:crafting_shapeless',
                  ingredients=[kelp if fmt >= 57 else dict(item=kelp)],
                  result={key: 'minecraft:slime_ball', 'count': 1})
    pack = dict(description=desc, pack_format=fmt)
    if fmt >= 88:
        pack = dict(description=desc, min_format=[fmt, 0], max_format=[fmt, 65535])
    meta, content = metadata(mc, loader, fmt)
    resource = f'data/{mod}/{directory}/slime_ball.json'
    if verify:
        with zipfile.ZipFile(path) as jar:
            assert jar.testzip() is None
            assert jar.read('icon.png') == Path('icon.png').read_bytes()
            assert json.loads(jar.read(resource)) == recipe
            assert json.loads(jar.read('pack.mcmeta'))['pack'] == pack
            raw = jar.read(meta).decode()
            if loader == 'Fabric':
                assert json.loads(raw)['depends']['minecraft'] == '=' + mc
            else:
                assert tomllib.loads(raw)['dependencies'][mod][0]['versionRange'] == f'[{mc}]'
    else:
        with zipfile.ZipFile(path, 'w') as jar:
            for entry, data in {
                'META-INF/MANIFEST.MF': 'Manifest-Version: 1.0\r\n\r\n',
                'LICENSE': Path('LICENSE').read_bytes(),
                'icon.png': Path('icon.png').read_bytes(),
                'pack.mcmeta': encode(dict(pack=pack)),
                resource: encode(recipe), meta: content
            }.items():
                jar.writestr(zipfile.ZipInfo(entry), data, zipfile.ZIP_DEFLATED)
    return f'[{filename}]({base}/releases/download/v{version}/{filename})'


out.mkdir(parents=True, exist_ok=True)
if not verify:
    for old in out.glob('craftable-slimeball-*.jar'):
        old.unlink()
for row in targets.strip().splitlines():
    mc, fmt, codes = row.split()
    cells = [build(mc, loader, int(fmt)) if code in codes else '—'
             for code, loader in loaders.items()]
    readme += '| ' + ' | '.join([mc, *cells]) + ' |\n'
readme += """
## Build

Run `./gradlew clean build` with Java 21 and Python 3.11+.
Gradle runs the resource generator and archive checks. Individual JARs
are in `build/libs` and the bundle is in `build/distributions`.
CI checks archive contents. Gameplay compatibility needs in-game testing.
"""
if verify:
    assert Path('README.md').read_text() == readme
    print('Verified', len(list(out.glob('*.jar'))), 'archives')
else:
    Path('README.md').write_text(readme)
