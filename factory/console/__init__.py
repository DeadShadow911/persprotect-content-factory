"""Local browser console; all production mutations belong to factory commands."""


def register(subparsers):
    parser = subparsers.add_parser('console', help='local Russian content-factory console (127.0.0.1 only)')
    parser.add_argument('--port', type=int, default=8765, help='loopback HTTP port; 0 or an occupied port chooses an available port')
    parser.add_argument('--no-browser', action='store_true', help='print the one-time URL without opening a browser')
    parser.set_defaults(fn=run)


def run(args):
    from .server import serve
    return serve(args.port, args.no_browser)
