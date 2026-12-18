import sys, zipfile
src, dex, out = sys.argv[1:4]
with zipfile.ZipFile(src) as zi, zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as zo:
    for it in zi.infolist():
        zo.writestr(it, zi.read(it.filename))
    zo.write(dex, 'classes.dex')
print('added classes.dex ->', out)
