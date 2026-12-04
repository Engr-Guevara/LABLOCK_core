import queue
import time


class ChoiceBroker:
    def __init__(self, bus):
        self.bus = bus
        self._q: "queue.Queue[str]" = queue.Queue()
        self.pending = None   

    def ask_choice(self, prompt, options, timeout=30):
       
        while not self._q.empty():
            self._q.get_nowait()                
        self.pending = {"prompt": prompt, "options": list(options)}
        self.bus.publish("prompt", **self.pending)
        end = time.time() + timeout
        try:
            while True:
                remaining = end - time.time()
                if remaining <= 0:
                    return None
                try:
                    raw = self._q.get(timeout=remaining)
                except queue.Empty:
                    return None
                choice = self._resolve(raw, options)
                if choice:
                    return choice
        finally:
            self.pending = None

    def submit_choice(self, raw):
        self._q.put(str(raw).strip())

    @staticmethod
    def _resolve(raw, options):
        if raw in options:
            return raw
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1]
        return None


def attach_console_printer(bus):
    def _print(ev):
        t = ev["type"]
        if t == "prompt":
            print(f"\n? {ev['prompt']}")
            for i, o in enumerate(ev["options"], 1):
                print(f"   {i}) {o}")
        elif t == "status":
            print(f"[{ev['state']}] {ev['message']}")
        elif t in ("inspection", "alert", "error"):
            print(f"[{t.upper()}] {ev.get('message', ev)}")
    bus.subscribe(_print)