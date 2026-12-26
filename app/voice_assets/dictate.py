"""Browser Python via Brython. PCM and interim dictation stay in this tab."""

from browser import aio, document, window

model = None
current = None


class Dictation:
    def __init__(self, button):
        self.button = button
        self.field = document.querySelector(".genie-entry")
        self.status = document.querySelector(".dictation-status")
        self.prefix = self.field.value.strip()
        self.original = self.field.value
        self.confirmed = ""
        self.partial = ""
        self.stream = self.ctx = self.node = self.source = self.rec = None
        self.stopping = False
        self.interval = self.timeout = None

    def notify(self, text):
        self.status.textContent = text

    def render(self):
        if current is not self:
            return
        draft = " ".join(s for s in (self.prefix, self.confirmed, self.partial) if s)
        self.field.value = draft[:600]
        self.field.scrollLeft = self.field.scrollWidth
        if len(draft) >= 600:
            self.finish("Message limit reached. Review before sending.")

    def interim(self, event):
        self.partial = event.result.partial
        self.render()

    def final(self, event):
        if current is not self:
            return
        self.confirmed = (self.confirmed + " " + event.result.text).strip()
        self.partial = ""
        self.render()
        if self.stopping:
            self.finish()

    def process(self, event):
        if current is self and not self.stopping and self.rec is not None:
            self.rec.acceptWaveform(event.inputBuffer)

    def release(self):
        if self.stream is not None:
            for track in self.stream.getTracks():
                track.stop()
            self.stream = None
        if self.node is not None:
            self.node.onaudioprocess = None
            self.node.disconnect()
            self.node = None
        if self.source is not None:
            self.source.disconnect()
            self.source = None
        if self.ctx is not None:
            self.ctx.close()
            self.ctx = None

    def finish(self, reason=""):
        global current
        if current is not self:
            return
        current = None
        self.release()
        if self.rec is not None:
            self.rec.remove()
            self.rec = None
        if self.interval is not None:
            window.clearInterval(self.interval)
        if self.timeout is not None:
            window.clearTimeout(self.timeout)
        self.button.classList.remove("listening")
        self.button.setAttribute("aria-label", "Voice input")
        self.button.setAttribute("aria-pressed", "false")
        self.button.querySelector("i").textContent = "mic"
        self.field.readOnly = False
        if not self.confirmed and not self.partial:
            self.field.value = self.original
        self.notify(
            reason
            or (
                "Review your words, then press Send."
                if self.field.value != self.original
                else "No speech detected. Try again."
            )
        )

    def stop(self):
        if current is not self or self.stopping:
            return
        self.stopping = True
        self.release()
        if self.rec is None:
            self.finish("Dictation stopped.")
            return
        self.notify("Finishing…")
        self.rec.retrieveFinalResult()
        window.setTimeout(self.finish, 1300)

    def guard(self):
        if not self.button.isConnected or document.hidden:
            self.finish("Dictation stopped.")

    async def start(self):
        global model
        self.button.classList.add("listening")
        self.button.setAttribute("aria-label", "Stop listening")
        self.button.setAttribute("aria-pressed", "true")
        self.button.querySelector("i").textContent = "stop"
        self.field.readOnly = True
        self.interval = window.setInterval(self.guard, 200)
        self.timeout = window.setTimeout(self.stop, 90000)
        stage = "audio"
        try:
            if not window.isSecureContext or not hasattr(window.navigator, "mediaDevices"):
                self.finish("Use Chrome on localhost or HTTPS to enable the microphone.")
                return
            self.ctx = window.AudioContext.new({"sampleRate": 16000})
            await self.ctx.resume()
            if current is not self:
                return
            stage = "model"
            if model is None:
                self.notify("Loading offline English dictation (40 MB on first use)…")
                candidate = await window.Vosk.createModel(
                    window.location.origin + "/voice/english-0.15.tar.gz", -1
                )
                if current is not self:
                    candidate.terminate()
                    return
                model = candidate
            stage = "permission"
            self.notify("Allow microphone access to start speaking.")
            stream = await window.navigator.mediaDevices.getUserMedia(
                {
                    "audio": {"channelCount": 1, "echoCancellation": True, "noiseSuppression": True},
                    "video": False,
                }
            )
            if current is not self:
                for track in stream.getTracks():
                    track.stop()
                return
            self.stream = stream
            stage = "recognizer"
            self.rec = model.KaldiRecognizer.new(self.ctx.sampleRate)
            self.rec.on("result", self.final)
            self.rec.on("partialresult", self.interim)
            self.source = self.ctx.createMediaStreamSource(stream)
            self.node = self.ctx.createScriptProcessor(2048, 1, 1)
            self.node.onaudioprocess = self.process
            self.source.connect(self.node)
            self.node.connect(self.ctx.destination)
            self.notify("Listening in English · Tap stop when done.")
        except Exception:
            window.console.warn("Dictation failed during", stage)
            self.finish(
                {
                    "permission": "Microphone unavailable. Allow access in site settings and check your device.",
                    "model": "Speech files could not load. Check your connection and retry.",
                }.get(stage, "Cannot start dictation. Try Chrome or Edge.")
            )


def click(event):
    global current
    button = document.querySelector(".genie-mic")
    if not button:
        return
    if button.contains(event.target):
        event.preventDefault()
        if current is not None:
            current.stop()
        else:
            current = Dictation(button)
            aio.run(current.start())
    elif document.querySelector(".genie-send").contains(event.target):
        prepare(event)


def prepare(event):
    if current is not None:
        event.preventDefault()
        event.stopImmediatePropagation()
        current.stop()
        return
    field = document.querySelector(".genie-entry")
    if field and field.value.strip() and not document.querySelector(".genie-send").disabled:
        event.preventDefault()
        document.querySelector(".dictation-status").textContent = ""
        field.dispatchEvent(window.CustomEvent.new("twiggy-submit", {"detail": field.value}))
        field.value = ""


def key(event):
    if event.key == "Escape" and current is not None:
        current.stop()
    elif event.key == "Enter" and event.target == document.querySelector(".genie-entry"):
        prepare(event)


def leave(event):
    if current is not None:
        current.finish("Dictation stopped.")


document.addEventListener("click", click, True)
document.addEventListener("keydown", key, True)
window.addEventListener("pagehide", leave)
