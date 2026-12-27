"""Jarvis Command SDK - Core interfaces for building voice commands.

Usage:
    from jarvis_command_sdk import IJarvisCommand, CommandResponse, JarvisParameter
"""

from .auth import AuthStatus, MissingSecretsError, TokenBundle
from .color import Color, NAMED_COLORS, resolve_color
from .command import (
    IJarvisCommand,
    PreRouteResult,
    FastPathPattern,
    CommandExample,
    CommandAntipattern,
    callback,
)
from .field_spec import FieldSpec
from .proposable import ProposableAction, BlastTier
from .device_events import DeviceEventsBackend, device_state_changed, set_device_events_backend, watches_states
from .board_tiles import (
    BoardTile,
    TileButton,
    TileRow,
    ValueTile,
    ListTile,
    StatusTile,
    ChartTile,
    ChartSeries,
    TileNotice,
    TileData,
    TILE_SHAPE_SIZES,
    TilesBackend,
    set_tiles_backend,
    tiles_changed,
)
from .record_summary import DataBrowserMode, RecordSummary
from .context_provider import (
    CALL_CONTEXT,
    CHECKIN_ITEMS,
    CHECKIN_MAX_ITEMS,
    TIER_IF_ASKED,
    TIER_STATE,
    CallContextField,
    CheckinItem,
    ContextOperation,
    ContextResult,
    call_context_operation,
    call_context_result,
    checkin_items_operation,
    checkin_items_result,
)
from .parameter import IJarvisParameter, JarvisParameter
from .image import (
    IMAGE_MIME_TYPES,
    IMAGE_SCHEMA_MARKER,
    MAX_IMAGE_BYTES,
    MAX_IMAGES,
    ImageValidationError,
    JarvisImage,
    coerce_images,
)
from .secret import IJarvisSecret, JarvisSecret
from .authentication import SHARED_PROVIDERS, AuthenticationConfig, validate_sign_ins
from .button import IJarvisButton
from .package import JarvisPackage
from .response import CommandResponse, ReferenceableItem
from .request import RequestInformation
from .validation import ValidationResult
from .interactive import (
    InteractiveList,
    InteractiveSection,
    InteractiveRow,
    InteractiveRowAction,
    InteractiveAction,
    RequiresRecordField,
)
from .agent import IJarvisAgent, AgentSchedule, Alert
from .daemon import IJarvisDaemon
from .device_protocol import IJarvisDeviceProtocol, DiscoveredDevice, DeviceControlResult, InputRequest, LiveStream, WebRtcStream
from .camera import IJarvisCamera, CameraCapabilities, CameraEvent
from .device_manager import IJarvisDeviceManager, DeviceManagerDevice
from .device_types import device_types, device_type
from .prompt_provider import IJarvisPromptProvider
from .storage import JarvisStorage, StorageBackend, set_backend, get_backend
from .inbox import (
    ATTACHMENT_MAX_FILE_BYTES,
    ATTACHMENT_MAX_ITEM_BYTES,
    ATTACHMENT_MIME_TYPES,
    Attachment,
    InboxBackend,
    JarvisInbox,
    get_inbox_backend,
    set_inbox_backend,
    validate_attachments,
)
from .signals import (
    JarvisSignals,
    SignalsBackend,
    set_signals_backend,
    get_signals_backend,
)
from .logger import LoggerBackend, get_logger, set_logger_backend, get_logger_backend
from .llm import LLMBackend, llm_chat_text, set_llm_backend, get_llm_backend
from .oauth import OAuthBackend, get_access_token, get_access_token_info, get_oauth_backend, set_oauth_backend
from .cc_http import CCHttpBackend, cc_post, set_cc_backend, get_cc_backend
from .channel import Channel, ChannelImage, ChannelReply, CommandReply, Outgoing, clip_to_wav, split_reply
from .timer import (
    TimerBackend,
    set_timer_backend,
    get_timer_backend,
    timer_set,
    timer_cancel,
    timer_list_active,
    timer_get,
    timer_find_by_label,
    timer_clear_all,
)
from .audio_control import (
    AudioControlBackend,
    set_audio_control_backend,
    get_audio_control_backend,
    audio_set_volume_percent,
    audio_adjust_volume_percent,
    audio_set_muted,
    audio_speak,
)
from .alert_queue import (
    AlertQueueBackend,
    set_alert_queue_backend,
    get_alert_queue_backend,
    alerts_pending,
    alerts_flush,
    alerts_remove,
    alerts_count,
)
from .command_invoker import (
    CommandInvokerBackend,
    invoke_command,
    set_command_invoker_backend,
    get_command_invoker_backend,
)
from .context import (
    get_current_user_id,
    get_home_context,
    home_location,
    set_current_user_id,
    set_home_context,
)
from .date_keys import DateKeys, ALL_DATE_KEYS
from .geocoding import GeocodingHelper, GeocodingResult
from .bluetooth_audio import BluetoothAudio, BluetoothSinkInfo
from .process import process_alive
from .settings import UserSettings
from .music import (
    ARTWORK_MAX_BYTES,
    ARTWORK_MIME_TYPES,
    PLAYBACK_ACTIONS,
    PLAYBACK_STATES,
    REPEAT_MODES,
    IJarvisMusicCommand,
    PlaybackArtwork,
    PlaybackBackend,
    PlaybackState,
    get_playback_backend,
    set_playback_backend,
)
from .forge import generate_spec, generate_spec_markdown

__all__ = [
    # Command interface
    "IJarvisCommand",
    # Music commands (now-playing + transport controls)
    "IJarvisMusicCommand",
    "PlaybackState",
    "PlaybackArtwork",
    "PlaybackBackend",
    "set_playback_backend",
    "get_playback_backend",
    "PLAYBACK_STATES",
    "PLAYBACK_ACTIONS",
    "REPEAT_MODES",
    "ARTWORK_MIME_TYPES",
    "ARTWORK_MAX_BYTES",
    "PreRouteResult",
    "FastPathPattern",
    "CommandExample",
    "CommandAntipattern",
    "callback",
    # Command-data browser
    "FieldSpec",
    # Proposable actions (agent proposes command → confirm card)
    "ProposableAction",
    "BoardTile",
    "TileButton",
    "TileRow",
    "ValueTile",
    "ListTile",
    "StatusTile",
    "ChartTile",
    "ChartSeries",
    "TileNotice",
    "TileData",
    "TILE_SHAPE_SIZES",
    "TilesBackend",
    "set_tiles_backend",
    "tiles_changed",
    "DeviceEventsBackend",
    "set_device_events_backend",
    "device_state_changed",
    "watches_states",
    "BlastTier",
    "RecordSummary",
    "ContextOperation",
    "ContextResult",
    "CALL_CONTEXT",
    "TIER_IF_ASKED",
    "TIER_STATE",
    "CallContextField",
    "call_context_operation",
    "call_context_result",
    "CHECKIN_ITEMS",
    "CHECKIN_MAX_ITEMS",
    "CheckinItem",
    "checkin_items_operation",
    "checkin_items_result",
    "DataBrowserMode",
    # Auth primitives
    "AuthStatus",
    "MissingSecretsError",
    "TokenBundle",
    # Named colors
    "Color",
    "NAMED_COLORS",
    "resolve_color",
    # Parameters
    "IJarvisParameter",
    "JarvisParameter",
    # Image parameters (photos attached in mobile chat)
    "JarvisImage",
    "ImageValidationError",
    "coerce_images",
    "IMAGE_MIME_TYPES",
    "IMAGE_SCHEMA_MARKER",
    "MAX_IMAGES",
    "MAX_IMAGE_BYTES",
    # Secrets
    "IJarvisSecret",
    "JarvisSecret",
    # Authentication
    "AuthenticationConfig",
    "SHARED_PROVIDERS",
    "validate_sign_ins",
    # Buttons
    "IJarvisButton",
    # Packages
    "JarvisPackage",
    # Response
    "CommandResponse",
    "ReferenceableItem",
    # Request
    "RequestInformation",
    # Validation
    "ValidationResult",
    # Interactive list payloads
    "InteractiveList",
    "InteractiveSection",
    "InteractiveRow",
    "InteractiveRowAction",
    "InteractiveAction",
    "RequiresRecordField",
    # Agent interface
    "IJarvisAgent",
    "AgentSchedule",
    "Alert",
    # Daemon interface
    "IJarvisDaemon",
    # Device protocol interface
    "IJarvisDeviceProtocol",
    "DiscoveredDevice",
    "LiveStream",
    "WebRtcStream",
    "IJarvisCamera",
    "CameraCapabilities",
    "CameraEvent",
    "DeviceControlResult",
    "InputRequest",
    # Device manager interface
    "IJarvisDeviceManager",
    "DeviceManagerDevice",
    # Device-type catalogue (device_types.json)
    "device_types",
    "device_type",
    # Prompt provider interface
    "IJarvisPromptProvider",
    # Storage
    "JarvisStorage",
    "StorageBackend",
    "set_backend",
    "get_backend",
    # Inbox
    "JarvisInbox",
    "InboxBackend",
    "set_inbox_backend",
    "get_inbox_backend",
    "Attachment",
    "validate_attachments",
    "ATTACHMENT_MAX_FILE_BYTES",
    "ATTACHMENT_MAX_ITEM_BYTES",
    "ATTACHMENT_MIME_TYPES",
    # Signals (producer side of the Signal Bus)
    "JarvisSignals",
    "SignalsBackend",
    "set_signals_backend",
    "get_signals_backend",
    # Logger / LLM / command-center HTTP backends (injected by the node runtime)
    "LoggerBackend",
    "get_logger",
    "set_logger_backend",
    "get_logger_backend",
    "LLMBackend",
    "llm_chat_text",
    "set_llm_backend",
    "get_llm_backend",
    "OAuthBackend",
    "get_access_token",
    "get_access_token_info",
    "set_oauth_backend",
    "get_oauth_backend",
    "CCHttpBackend",
    "cc_post",
    # Chat-service channels (a daemon's calls to Jarvis)
    "Channel",
    "ChannelImage",
    "ChannelReply",
    "CommandReply",
    "Outgoing",
    "clip_to_wav",
    "split_reply",
    "set_cc_backend",
    "get_cc_backend",
    # Timer / audio control / alert queue / command invoker (injected by the node runtime)
    "TimerBackend",
    "set_timer_backend",
    "get_timer_backend",
    "timer_set",
    "timer_cancel",
    "timer_list_active",
    "timer_get",
    "timer_find_by_label",
    "timer_clear_all",
    "AudioControlBackend",
    "set_audio_control_backend",
    "get_audio_control_backend",
    "audio_set_volume_percent",
    "audio_adjust_volume_percent",
    "audio_set_muted",
    "audio_speak",
    "AlertQueueBackend",
    "set_alert_queue_backend",
    "get_alert_queue_backend",
    "alerts_pending",
    "alerts_flush",
    "alerts_remove",
    "alerts_count",
    "CommandInvokerBackend",
    "invoke_command",
    "set_command_invoker_backend",
    "get_command_invoker_backend",
    # Date keys
    "DateKeys",
    "ALL_DATE_KEYS",
    # Geocoding
    "GeocodingHelper",
    "GeocodingResult",
    # Bluetooth audio routing
    "BluetoothAudio",
    "BluetoothSinkInfo",
    # Process introspection
    "process_alive",
    # Settings
    "UserSettings",
    # User context
    "get_current_user_id",
    "set_current_user_id",
    # Household home context (location, ... injected by command-center)
    "get_home_context",
    "set_home_context",
    "home_location",
    # Forge spec generation
    "generate_spec",
    "generate_spec_markdown",
]

__version__ = "0.37.0"
