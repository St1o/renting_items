import time
from django.core.management.base import BaseCommand
from core.views import process_due

class Command(BaseCommand):
    help = "Process persisted deadlines, once or continuously."
    def add_arguments(self,parser):parser.add_argument("--loop",action="store_true")
    def handle(self,*args,**options):
        while True:
            process_due()
            if not options["loop"]:break
            time.sleep(1)
