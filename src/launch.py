import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
if sys.argv[1:]==['--check-documents']:
    from check_documents import main
    main()
else:
    from engine import run
    run()
