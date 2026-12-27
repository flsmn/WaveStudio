"""One active background task and one replaceable pending task, with cancellation."""
from dataclasses import dataclass
from threading import Condition,Event
from PySide6.QtCore import QThread,Signal,QObject


@dataclass(frozen=True)
class TaskResult:
    token: int
    value: object = None
    error: str = ''


class PreparationThread(QThread):
    completed=Signal(object)

    def __init__(self,parent=None):
        super().__init__(parent);self.condition=Condition();self.pending=None;self.active=None;self.closing=False

    def submit(self,token,function):
        with self.condition:
            if self.active:self.active.set()
            if self.pending:self.pending[2].set()
            self.pending=(token,function,Event());self.condition.notify()

    def cancel(self):
        with self.condition:
            if self.active:self.active.set()
            if self.pending:self.pending[2].set()
            self.pending=None

    def shutdown(self):
        self.cancel()
        with self.condition:self.closing=True;self.condition.notify()
        self.wait()  # bounded single job; never terminate a decoder or numpy allocation

    def run(self):
        while True:
            with self.condition:
                while self.pending is None and not self.closing:self.condition.wait()
                if self.closing:return
                token,function,event=self.pending;self.pending=None;self.active=event
            try:
                value=function(event)
                result=TaskResult(token,value)
            except Exception as error:result=TaskResult(token,error=str(error))
            with self.condition:self.active=None
            if not event.is_set():self.completed.emit(result)
            # Do not retain the previous decoded result while the next task allocates.
            result=None;value=None;function=None


class PreparationQueue(QObject):
    """GUI-owned delivery gate; cancelled/stale results never call callbacks."""
    def __init__(self,parent=None):
        super().__init__(parent);self.token=0;self.callback=None;self.closed=False
        self.thread=PreparationThread(self);self.thread.completed.connect(self._done);self.thread.start()

    def submit(self,function,callback):
        if self.closed:return
        self.token+=1;self.callback=callback;self.thread.submit(self.token,function)
        return self.token

    def cancel(self):
        self.token+=1;self.callback=None;self.thread.cancel()

    def _done(self,result):
        if result.token==self.token and self.callback and not self.closed:
            callback=self.callback;self.callback=None;callback(result)

    def shutdown(self):
        self.closed=True;self.cancel();self.thread.shutdown()
