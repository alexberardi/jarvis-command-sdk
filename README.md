# jarvis-command-sdk

Core interfaces for building Jarvis voice assistant packages — commands, agents, device protocols, and device managers.

> **Tip:** Use the [Forge](https://pantry.jarvisautomation.io/forge) to generate packages from natural language — it uses this SDK's auto-generated spec as its system prompt.

## Installation

The SDK is not published on PyPI; install it from this repository:

```bash
pip install git+https://github.com/alexberardi/jarvis-command-sdk.git
```

To pin a specific commit:

```bash
pip install git+https://github.com/alexberardi/jarvis-command-sdk.git@<commit-sha>
```

Contributors (editable install, with dev extras):

```bash
pip install -e ".[dev]"
```

## Usage

```python
from jarvis_command_sdk import (
    IJarvisCommand,
    CommandResponse,
    CommandExample,
    JarvisParameter,
    JarvisSecret,
    RequestInformation,
)


class GetStockPriceCommand(IJarvisCommand):
    @property
    def command_name(self) -> str:
        return "get_stock_price"

    @property
    def description(self) -> str:
        return "Get real-time stock prices by ticker symbol"

    @property
    def parameters(self):
        return [
            JarvisParameter("ticker", "string", required=True, description="Stock ticker symbol"),
        ]

    @property
    def required_secrets(self):
        return [
            JarvisSecret("FINNHUB_API_KEY", "Finnhub API key", "integration", "string"),
        ]

    @property
    def keywords(self):
        return ["stock", "price", "ticker", "market"]

    def generate_prompt_examples(self):
        return [
            CommandExample("what's Apple's stock price", {"ticker": "AAPL"}, is_primary=True),
            CommandExample("check Tesla stock", {"ticker": "TSLA"}),
        ]

    def generate_adapter_examples(self):
        return self.generate_prompt_examples()

    def run(self, request_info, **kwargs):
        ticker = kwargs["ticker"]
        # Fetch stock price using your API...
        return CommandResponse.success_response({"ticker": ticker, "price": 150.00})
```

## Secrets that show only for some choices

`show_when` hides a secret in the settings UI until other secrets hold one of the listed
values (every key must match). A hidden secret is not required: `execute()` and
`needs_auth()` skip it, and `secret.is_shown(values)` gives the same answer to a host.

```python
JarvisSecret("EMAIL_PROVIDER", "Email provider", "user", "string",
             enum_values=["gmail", "imap", "yahoo"])
JarvisSecret("IMAP_HOST", "IMAP server", "user", "string", is_sensitive=False,
             show_when={"EMAIL_PROVIDER": ["imap", "yahoo"]})
```

The controlling key may be declared by another command that shares the auth provider.

## Signing in with Google or Microsoft (0.34.0)

Google and Microsoft are shared sign-in providers: name the provider and the scopes you
need, nothing else. Jarvis signs each person in once per provider, merges the scopes of
every installed package, stores and refreshes the tokens, and hands `run()` a fresh one.

```python
from jarvis_command_sdk import AuthenticationConfig, get_access_token

authentication = AuthenticationConfig(
    type="oauth", provider="google",
    scopes=["https://www.googleapis.com/auth/calendar.readonly"],
)

def run(self, request_info, **kwargs):
    token = get_access_token("google")   # None when not signed in (or no host)
```

Any other provider (Spotify, Home Assistant) keeps today's form with its own
`friendly_name`, `client_id`, URLs and `keys`; so does Google with a `client_id` of your own.

## Which account a package uses: `sign_ins` (0.37.0)

A package that works with a shared account says so in its manifest, so Accounts can offer
it after someone signs in to that provider:

```yaml
# jarvis_package.yaml
secrets:
  - key: CALENDAR_TYPE
    scope: user
    value_type: string
    enum_values: [google, microsoft, icloud]
sign_ins:
  - provider: microsoft          # google or microsoft (SHARED_PROVIDERS)
    setting:                     # optional: what to set so the package uses this account
      key: CALENDAR_TYPE         # a scope: user secret this package declares
      value: microsoft
  - provider: google
    setting: {key: CALENDAR_TYPE, value: google}
```

`validate_sign_ins(manifest)` returns the errors (empty when fine): an unknown provider, or
a `setting.key` that isn't a user secret the package declares.

## Whose token it is (0.36.0)

`get_access_token_info(provider)` returns the token with its account, or `None`:

```python
info = get_access_token_info("spotify")   # {"token": "...", "account": "home"}
if info and info["account"] == "home":
    ...   # the household's shared sign-in, not the person who asked
```

`account` is `"home"` for the household's sign-in, the asking person as the host names
them, or `None` when the host can't tell. `get_access_token()` is unchanged.

## Content filter for children (0.35.0)

`request_info.content_filter` says what the speaker or user may be served. It is `None`
(no filter) for an adult, an unknown speaker, or an older command-center, and
`"no_explicit"` for a child: leave out explicit content. Commands that serve no content can ignore it.

```python
def run(self, request_info, **kwargs):
    if request_info.content_filter == "no_explicit":
        tracks = [t for t in tracks if not t["explicit"]]
```

## Image parameters (photos from mobile chat)

A command can take the photos a user attached in mobile chat. Declare a parameter with
`param_type="image"` (`"array<image>"` is an accepted alias with the same meaning).
`run()` then receives **a list of `JarvisImage`**, always a list even for one photo, in
the order the user attached them: at most 4 photos, each at most 2 MiB.

```python
from jarvis_command_sdk import (
    IJarvisCommand, CommandResponse, CommandExample, JarvisParameter, JarvisImage,
)

class IdentifyPlantCommand(IJarvisCommand):
    command_name = "identify_plant"
    description = "Identify a plant from a photo the user attached"
    keywords = ["plant", "identify"]
    required_secrets = []

    @property
    def parameters(self):
        return [JarvisParameter("photos", "image", required=True, description="Photos of the plant.")]

    def generate_prompt_examples(self):
        return [CommandExample("what plant is this?", {"photos": [1]}, is_primary=True)]

    def generate_adapter_examples(self):
        return self.generate_prompt_examples()

    def run(self, request_info, **kwargs):
        photos: list[JarvisImage] = kwargs["photos"]   # always a list, attach order
        first = photos[0]
        species = my_vision_api(first.as_data_url())   # or first.data / first.save("/tmp/plant")
        return CommandResponse.success_response(
            {"species": species, "photo": f"{first.width}x{first.height} {first.mime}"}
        )
```

`JarvisImage`: `.data` (bytes), `.mime` (`image/jpeg` | `image/png` | `image/webp`,
sniffed from the bytes, never trusted from the wire), `.size_bytes`, `.width` / `.height`
(read from the file header with no Pillow needed; `None` if unparseable; the stored
dimensions, before any EXIF rotation), `.save(path)` (adds `.jpg`/`.png`/`.webp` when the
path has no extension, returns the path), `.as_base64()`, `.as_data_url()`, `.to_pil()`
(needs Pillow: add `JarvisPackage("Pillow")` to `required_packages`). `repr()` never
includes the bytes, so logging an image is safe.

Photos only arrive from mobile chat; a voice request never carries any. If the model calls
the command without photos (or with photo numbers the server could not resolve), `execute()`
returns a validation error and `run()` is not called. Bad input (more than 4, over 2 MiB,
not JPEG/PNG/WebP) is rejected the same way.

## Inbox items with images or video

`JarvisInbox(...).post()` returns a string tag (`"ok"`, or a failure tag), never raises, and can
carry attachments: bytes or a file path, plus the mime type.

```python
from jarvis_command_sdk import Attachment, JarvisInbox

tag = JarvisInbox("comfyui").post(
    title="Your picture is ready",
    attachments=[
        Attachment(path="/tmp/out.png", mime="image/png"),          # filename defaults to "out.png"
        Attachment(data=video_bytes, mime="video/mp4", filename="clip.mp4"),
    ],
    create_push_notification=True,
    target_type="user", user_id=request_info.user_id,
)
```

The SDK checks them before the upload, against jarvisd's defaults: `image/png`, `image/jpeg`,
`image/webp`, `image/gif`, `video/mp4` and `video/webm` (the bytes must match the mime; no SVG),
at most 25 MiB per file and 50 MiB per item. The failure tags are `"attachment_type"`,
`"attachment_too_large"` and `"invalid"` (a missing file, or both or neither of `data`/`path`).
A node that predates attachments returns `"attachments_unsupported"`. jarvisd's caps are
settings and the server has the last word: if a cap was lowered, the upload fails at the server
and you get the backend's failure tag (such as `"http_error"`).

## Logging, LLM and command-center calls

The node runtime injects these backends; without one (tests, Pantry container validation)
they fall back and never raise:

```python
from jarvis_command_sdk import get_logger, llm_chat_text, cc_post

log = get_logger("my_command")          # stdlib logging.getLogger without a backend
text = llm_chat_text("Tell me a joke.")  # str, or None without a backend / on error
resp = cc_post("/api/v0/some/endpoint", {"k": "v"})  # dict, or None
```

## Timers, volume, alerts and calling other commands

Also injected by the node runtime, and also never raising (safe default without a backend):

```python
from jarvis_command_sdk import (
    timer_set, timer_find_by_label, timer_cancel,
    audio_adjust_volume_percent, audio_speak,
    alerts_flush, invoke_command,
)

timer_id = timer_set(600, label="pasta")   # id, or None; the node fires and speaks it
if (tid := timer_find_by_label("pasta")):
    timer_cancel(tid)                      # True / False
level = audio_adjust_volume_percent(+10)   # new level 0-100, or None
audio_speak("Volume up.")                  # True / False
alerts = alerts_flush()                    # list[Alert], removed from the queue
resp = invoke_command("get_weather", request_info, city="Boston")  # CommandResponse, or None
```

## Music commands: what's playing, and the transport controls

A command that plays audio subclasses `IJarvisMusicCommand` instead of `IJarvisCommand`. It is
still a regular command; on top, it tells the node what is playing and takes its controls, so the
display, the mobile app and "pause the music" work for every provider the same way:

```python
from jarvis_command_sdk import IJarvisMusicCommand, PlaybackState

class RadioCommand(IJarvisMusicCommand):
    @property
    def playback_binary(self) -> str:
        return "mpv"                         # the player process: ducked, and stopped on takeover

    def playback_status(self) -> PlaybackState | None:
        if not self._player.running:
            return None                      # nothing playing
        return PlaybackState(state="playing", media_title=self._station,
                             actions=("pause", "play", "volume"))

    def playback_control(self, action, **args):
        ...                                  # one of PLAYBACK_ACTIONS
        return self.playback_status()        # read back from the player, never assumed
```

Call `self.report()` when the player changes on its own (a new track, another app pausing it).
`playback_artwork()` may return the cover as `PlaybackArtwork(data=..., mime=...)`; never a URL.

## Daemons: a connection the node keeps open

An `IJarvisAgent` runs on an interval and returns. An `IJarvisDaemon` is started once and kept
running, for a package that must hold a connection open (a chat service's gateway, a device
bridge's socket). Put it in `daemons/<name>/daemon.py`:

```python
import asyncio
from jarvis_command_sdk import IJarvisDaemon, JarvisSecret


class Bridge(IJarvisDaemon):
    name = "bridge"
    description = "Keeps the bridge's connection open."
    required_secrets = [JarvisSecret("BRIDGE_TOKEN", "The bridge's token", "integration", "string")]

    async def run(self) -> None:
        conn = await connect()
        try:
            async for event in conn:
                handle(event)
        finally:
            await conn.close()
```

- `run()` is awaited once. The node cancels it to stop the daemon (uninstall, shutdown, a changed
  secret), so release what you hold in `finally`.
- If `run()` returns or raises, the daemon is restarted after a delay; one that keeps failing marks
  its package failed in the app.
- Each daemon runs in its own process, on one node of the household.
- When polling on an interval is enough, use `IJarvisAgent`.

Needs a node that runs daemons (jarvis-agent, from the release that follows SDK 0.17.0).

## Channels: a chat service people can message Jarvis from

A channel package is a daemon that holds a chat service's connection (Discord, Slack, ...) and
hands Jarvis what people send. Jarvis decides who an account is (people link theirs in the app
with a code), runs the chat turn and answers. `Channel` is the package's line to Jarvis:

```python
from jarvis_command_sdk import Channel, ChannelImage, IJarvisDaemon, split_reply

channel = Channel("myservice")          # your service's name: a-z, 0-9, _

async def on_message(event):            # your client library's callback
    reply = await channel.message(str(event.author_id), f"dm:{event.channel_id}", event.text,
                                  [ChannelImage(photo) for photo in event.photos])
    if reply is None or not reply.linked:
        return                          # Jarvis unreachable, or a stranger: say nothing
    for part in split_reply(reply.say, 1900):
        await event.channel.send(part)

async def on_command(event):            # however your service spells commands
    answer = await channel.command(str(event.author_id), f"dm:{event.channel_id}", "link", code=event.arg)
    if answer:
        await event.respond(answer.text, private=answer.private)
```

- `message` waits for the whole chat turn (it can take minutes) without blocking your event loop.
- `place` is where it was said (a DM, a channel, a thread): Jarvis keeps one conversation per
  person and place.
- The commands are Jarvis's (`link`, `new`, `node`, `notify`, `status`); how a person
  types one is yours.
- A voice clip: `audio=await asyncio.to_thread(clip_to_wav, data)` turns whatever your service
  recorded into the WAV Jarvis takes (list `av` in your manifest's packages). Jarvis answers in
  text; show `reply.heard`, what it heard, above the answer. Two minutes at most.
- `await channel.deliver(send)` as a task sends reminders to people who opted in, and tells
  Jarvis the channel is running. `send(msg)` raises if it could not send; the message is then
  offered again.
- Answer only where you were asked, only linked accounts, and never mention or ping anyone.

Needs jarvisd and jarvis-agent from the release that follows SDK 0.18.0 (voice clips: 0.19.0).

## Cameras: live view from a device protocol

A protocol whose devices include cameras can let members watch them in the app:

```python
from jarvis_command_sdk import IJarvisDeviceProtocol, LiveStream

class MyCloudCams(IJarvisDeviceProtocol):
    async def get_live_stream(self, device):
        r = await self._api.generate_rtsp(device.cloud_id)   # your provider's call
        return LiveStream(r.url, expires_at=r.expires_at, extension={"token": r.extension_token})

    async def extend_live_stream(self, device, extension):
        r = await self._api.extend_rtsp(device.cloud_id, extension["token"])
        return LiveStream(r.url, expires_at=r.expires_at, extension={"token": r.extension_token})
```

A camera with a low-resolution stream can also return it as `LiveStream(url, sub_url=...)` (SDK
0.23.0): Jarvis watches it continuously when the household turns that on for the camera, and
opens `url` only for a visit.

- The node calls `get_live_stream` when someone opens the camera, and `extend_live_stream`
  before `expires_at` while they keep watching. Jarvis plays the `rtsp://`/`rtsps://` URL
  itself (H.264 video; AAC audio when present).
- Prefer short-lived credentials in the URL (a stream token). Local cameras that only take a
  login in the URL: ask the user for a **view-only** camera user, never the admin one. Jarvis
  holds the URL in memory while someone watches and keeps it out of its logs.
- Return None for devices without an RTSP stream. `get_stream_source` (a go2rtc recipe) is
  legacy: jarvisd does not call it.
- A provider that offers only WebRTC: implement `get_webrtc_stream(device, offer_sdp)` and
  return `WebRtcStream(answer_sdp, expires_at=..., extension={...})` with the provider's answer to
  Jarvis's receive-only offer, and `extend_webrtc_stream(device, extension)` if sessions expire.
  Jarvis asks for it when `get_live_stream` has nothing (SDK 0.21.0).

Needs jarvisd and jarvis-agent from the release that follows SDK 0.20.0.

## Cameras: doorbell presses, detections, snapshots and the chime

A camera package also subclasses `IJarvisCamera` (SDK 0.22.0). Jarvis never names a vendor:
features check what the camera can do and react to standard event kinds.

```python
from jarvis_command_sdk import IJarvisDeviceProtocol, IJarvisCamera, CameraCapabilities, CameraEvent

class MyDoorbells(IJarvisDeviceProtocol, IJarvisCamera):
    def camera_capabilities(self, device):
        return CameraCapabilities(doorbell=True, talk=True, snapshot=True, chime_mute=True,
                                  events={CameraEvent.RING, CameraEvent.MOTION, CameraEvent.PERSON})

    async def get_snapshot(self, device):          # JPEG bytes; optional
        return await self._api.snapshot(device.local_ip)

    async def set_chime_muted(self, device, seconds):   # 0 unmutes; optional
        return await self._api.silence_chime(device.local_ip, seconds)

    async def watch_events(self):                   # optional; the node runs it for you
        async for e in self._api.push_events():     # hold the cameras' event connections open
            if e.button:
                yield CameraEvent(entity_id=e.entity_id, kind=CameraEvent.RING)
            elif e.person:
                yield CameraEvent(entity_id=e.entity_id, kind=CameraEvent.PERSON)
```

- Only `camera_capabilities` is required. `talk` means the camera's RTSP stream has an ONVIF
  backchannel (Jarvis then sends members' voices to its speaker itself); `events` lists the kinds
  `watch_events` can report.
- Event kinds: `ring`, `motion`, `person`, `vehicle`, `animal`, `package`, `online`, `offline`.
  Anything else raises `ValueError`. `entity_id` is the one `discover()` gave the camera.
- The node starts `watch_events()` with the package, restarts it after a delay if it returns or
  raises, restarts it when secrets change, and stops it on uninstall; clean up in `finally`.
  One generator serves all the package's cameras: watch each camera on its own task.
- Report every press as `RING`: it is never dropped or delayed. Report motion and detections as
  they come; the node coalesces repeats.
- `set_chime_muted` should use the camera's own timed mute, so the chime comes back even if
  Jarvis stops.
- Reuse one login per camera, log out in `finally`, and back off when a login is refused: many
  cameras lock the account after a few failures.

Events, snapshots and the chime need the jarvisd and jarvis-agent release that follows SDK 0.22.0
(jarvis-server `docs/cc/camera-link.md`); older ones ignore them, and live view keeps working.

## Device state changes: charts that update at once

jarvisd reads the sensors a board chart shows every 5 minutes. A device manager or protocol
whose backend pushes changes (an MQTT broker, a websocket) can make charts update at once with
the optional `watch_states()` (0.32.0): an async generator that yields the `entity_id` of each
device whose state changed.

```python
class HomeAssistantManager(IJarvisDeviceManager):
    async def watch_states(self):                   # optional; the node runs it for you
        async with self._api.subscribe("state_changed") as events:
            async for e in events:
                yield e.entity_id                   # the id collect_devices gave it; never the state
```

- The node runs it for the package's lifetime, restarts it after a delay if it returns or
  raises, and forwards each id to jarvisd, which reads the new state through `get_state`.
- Yield every change you hear: the node batches them, and jarvisd ignores devices no chart
  records. A package that can only poll needs nothing; one that hears changes some other way
  can call `device_state_changed(entity_id)` itself.

## What's Included

| Module | Classes |
|--------|---------|
| `command` | `IJarvisCommand`, `PreRouteResult`, `CommandExample`, `CommandAntipattern` |
| `music` | `IJarvisMusicCommand`, `PlaybackState`, `PlaybackArtwork`, `PlaybackBackend` |
| `parameter` | `IJarvisParameter`, `JarvisParameter` |
| `image` | `JarvisImage`, `ImageValidationError`, `coerce_images` |
| `secret` | `IJarvisSecret`, `JarvisSecret` |
| `authentication` | `AuthenticationConfig` |
| `button` | `IJarvisButton` |
| `package` | `JarvisPackage` |
| `response` | `CommandResponse` |
| `request` | `RequestInformation` |
| `validation` | `ValidationResult` |
| `agent` | `IJarvisAgent`, `AgentSchedule`, `Alert` |
| `daemon` | `IJarvisDaemon` |
| `camera` | `IJarvisCamera`, `CameraCapabilities`, `CameraEvent` |
| `device_protocol` | `IJarvisDeviceProtocol`, `DiscoveredDevice`, `DeviceControlResult`, `LiveStream`, `WebRtcStream` |
| `device_manager` | `IJarvisDeviceManager`, `DeviceManagerDevice` |
| `logger` | `LoggerBackend`, `get_logger`, `set_logger_backend`, `get_logger_backend` |
| `llm` | `LLMBackend`, `llm_chat_text`, `set_llm_backend`, `get_llm_backend` |
| `cc_http` | `CCHttpBackend`, `cc_post`, `set_cc_backend`, `get_cc_backend` |
| `channel` | `Channel`, `ChannelImage`, `ChannelReply`, `CommandReply`, `Outgoing`, `split_reply` |
| `timer` | `TimerBackend`, `timer_set`, `timer_cancel`, `timer_list_active`, `timer_get`, `timer_find_by_label`, `timer_clear_all`, `set_timer_backend`, `get_timer_backend` |
| `audio_control` | `AudioControlBackend`, `audio_set_volume_percent`, `audio_adjust_volume_percent`, `audio_set_muted`, `audio_speak`, `set_audio_control_backend`, `get_audio_control_backend` |
| `alert_queue` | `AlertQueueBackend`, `alerts_pending`, `alerts_flush`, `alerts_remove`, `alerts_count`, `set_alert_queue_backend`, `get_alert_queue_backend` |
| `command_invoker` | `CommandInvokerBackend`, `invoke_command`, `set_command_invoker_backend`, `get_command_invoker_backend` |
| `forge` | `generate_spec()`, `generate_spec_markdown()` |
