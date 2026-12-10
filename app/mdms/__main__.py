import sys, os, glob
# Windows: no console (pythonw) leaves stdout/stderr as None; the console codepage may not be UTF-8.
for _n in ('stdout', 'stderr'):
    _s = getattr(sys, _n)
    if _s is None: setattr(sys, _n, open(os.devnull, 'w'))
    else:
        try: _s.reconfigure(encoding='utf-8', errors='replace')
        except Exception: pass
if len(sys.argv) > 1 and sys.argv[1] == 'cli':
    from .cli import main
    # cmd.exe does not expand wildcards (*.bin): do it here
    args = []
    for a in sys.argv[2:]:
        g = sorted(glob.glob(a)) if any(c in a for c in '*?[') else []
        args.extend(g or [a])
    main(args)
else:
    from .server import main; main(sys.argv[1:])
