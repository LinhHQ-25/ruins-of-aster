"""Copy unity/Scripts and unity/Editor C# sources into the assembled project (keeps existing .meta files; removes .cs files
that no longer exist in the source) so check.sh can run between full assemblies."""
import os, shutil, glob
W = '/home/claude/work'
A = W + '/assembly/RuinsOfAster/Assets'
for src, dst in ((W + '/unity/Scripts', A + '/Scripts'), (W + '/unity/Editor', A + '/Editor')):
    want = set()
    for root, _, files in os.walk(src):
        for f in files:
            if not f.endswith('.cs'):
                continue
            s = os.path.join(root, f)
            d = os.path.join(dst, os.path.relpath(s, src))
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(s, d)
            want.add(os.path.normpath(d))
    for d in glob.glob(dst + '/**/*.cs', recursive=True):
        if os.path.normpath(d) not in want:
            os.remove(d)
            if os.path.exists(d + '.meta'):
                os.remove(d + '.meta')
print('synced')
