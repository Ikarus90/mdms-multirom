import sys
if len(sys.argv) > 1 and sys.argv[1] == 'cli':
    from .cli import main; main(sys.argv[2:])
else:
    from .server import main; main(sys.argv[1:])
