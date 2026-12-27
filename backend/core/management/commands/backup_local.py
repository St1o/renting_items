import io
import zipfile
from datetime import datetime,timezone
from pathlib import Path
from django.conf import settings
from django.core.management import BaseCommand, call_command

class Command(BaseCommand):
    help="Export the database fixture and all private photos. Keep the ZIP private."
    def add_arguments(self,p):p.add_argument("destination")
    def handle(self,*args,**opts):
        destination=Path(opts["destination"])
        if destination.exists():raise ValueError("Destination already exists.")
        out=io.StringIO();call_command("dumpdata",exclude=["contenttypes","auth.permission"],stdout=out,indent=2)
        with zipfile.ZipFile(destination,"w",zipfile.ZIP_DEFLATED) as z:
            z.writestr("database.json",out.getvalue())
            if settings.MEDIA_ROOT.exists():
                for f in settings.MEDIA_ROOT.rglob("*"):
                    if f.is_file():z.write(f,"media/"+f.relative_to(settings.MEDIA_ROOT).as_posix())
        self.stdout.write(f"Saved {destination}. This backup contains private photos and credentials.")
