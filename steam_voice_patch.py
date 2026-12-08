"""Steam voice chat: faster retry when the assigned voice relay never answers.

  python steam_voice_patch.py status  <steamui folder>
  python steam_voice_patch.py apply   <steamui folder> [v1|v2]     (default: v2)
  python steam_voice_patch.py restore <steamui folder>

v1: new relay after about 10 s without an answer (group chats and calls you place).
v2: new relay after about 4-6 s, also for calls you accept, and relays that did not
    answer are skipped for 10 minutes.

Edits one JavaScript file, keeps its size identical, and saves a .voicebak copy first.
You can switch between v1 and v2 directly. Restart Steam afterwards.
A Steam update replaces the file, which also removes the patch.
"""
import pathlib
import sys

S = "this.m_VoiceCallState."
LIMIT = "let t=6e4;" + S + "m_targetAccountID!=0&&" + S + "m_eState==8&&(t=3e5),"
SAVE = "n=" + S + "m_chatRoom;this.EndVoiceChatInternal(!0),"
SCHEDULE = "this.m_ScheduledInitiate=" + S + "m_bInitiatedOneOnOneCall||" + S + "m_targetAccountID==0?"
ACCEPT = "SetBackgroundTimeout(()=>{this.ScheduledInitiate(t,n)},r):"
ANSWER = (
    "(WebRTC) Got response to InitiateWebRTCConnection with no local peer connection`),n.EndVoiceChatInternal(!1);"
    "else if(e.GetEResult()==1){let t=JSON.parse(e.Body().remote_description());"
)

# Shorter log texts make room, so the file size stays the same.
SHORTER = [
    ("(VoiceChat) Failure! Gave up after more than one minute trying to connect, last state was ", "(VoiceChat) Gave up, state "),
    ("(VoiceChat) InitiateVoiceChat called for new target account/room while already connected, ending prior session first", "(VoiceChat) New target, ending prior session"),
    ("(VoiceChat) ICE state is already connected after successful SetRemoteDescription, joining voice chat immediately", "(VoiceChat) ICE already connected, joining"),
    ("(VoiceChat) ICE state is not connected after successful SetRemoteDescription, waiting for UDP connetivity", "(VoiceChat) ICE not connected, waiting for UDP"),
]
SHORTER_V2 = SHORTER + [
    ("(VoiceChat) Browser doesn't support audio worklets, mic perf will suffer and may stutter/echo during repaint/high CPU usage", "(VoiceChat) No audio worklets"),
    ("(VoiceChat) Audio Worklets supported - high performance mic noisegate in use!", "(VoiceChat) Audio worklets in use"),
    ("(WebRTC) !! received 'offer' rather than 'answer' from InitiateWebRTCConnection, unexpected.", "(WebRTC) !! offer instead of answer (Initiate)"),
    ("(WebRTC) !! received 'offer' rather than 'answer' from UpdateWebRTCConnection, unexpected.", "(WebRTC) !! offer instead of answer (Update)"),
    ("(VoiceChat) ICE connection state now 'completed' or 'connected', proceeding to join voice chat", "(VoiceChat) ICE connected, joining"),
    ("(VoiceChat) Reached OnWebRTCConnectedAndVoiceChatConnected without voice chat id? Failing.", "(VoiceChat) No voice chat id, failing"),
    ("(WebRTC) Hit NotifyWebRTCUpdateRemoteDescriptionHandler while already updating, queing work", "(WebRTC) Already updating, queueing"),
    (" milliseconds to let prior EndVoiceChat finish...", "ms (prior call ending)"),
    ("(VoiceChat) Ignoring one-on-one voice chat request because partner is not a friend, is blocked, we are invisible, or we are DND", "(VoiceChat) Ignoring call: not a friend, blocked, invisible or DND"),
    ("(WebRTC) Ending then auto-re-initiating voice chat - without leave of chatroom if joined as attempt is quick rejoin", "(WebRTC) Quick rejoin without leaving the chat room"),
]

V1 = [
    # No relay answer after 8 s (state 5 or 7): ask for a new session, at most 8 times.
    (
        LIMIT,
        "if(e>8e3&&(" + S + "m_eState==5||" + S + "m_eState==7)&&" + S + "m_bInitiatedOneOnOneCall&&"
        + S + "m_nFailuresThisInitiate<8){this.BackOffAndRetryInitiateVoiceChat();return}" + LIMIT,
    ),
    # Remember who placed the call before EndVoiceChatInternal clears the flag.
    (SAVE, SAVE.replace(";", ",i=" + S + "m_bInitiatedOneOnOneCall&&" + S + "m_eState<8;", 1)),
    (SCHEDULE, "this.m_ScheduledInitiate=i||t==0?"),
] + SHORTER

V2 = [
    # Relay assigned: skip it if it recently failed, else note it and the time on the peer connection.
    (
        ANSWER,
        ANSWER + "let r=/candidate:\\S+ \\d+ udp \\d+ (\\S+ \\d+)/i.exec(t.sdp)?.[1],a=performance.now();"
        "if(n.m_dead?.[r]>a-6e5&&n.m_VoiceCallState.m_nFailuresThisInitiate<5){"
        "n.LogMsg(`(VoiceChat) Skipping dead relay `+r),n.BackOffAndRetryInitiateVoiceChat();return}"
        "n.m_PeerConnection.v=[r,a];",
    ),
    # No answer 4 s after the relay was assigned: ask for a new session, at most 8 times.
    (
        LIMIT,
        "let v=this.m_PeerConnection?.v,s=this.m_VoiceCallState;"
        "if(v&&performance.now()-v[1]>4e3&&(s.m_eState==5||s.m_eState==7)&&s.m_nFailuresThisInitiate<8)"
        "{this.BackOffAndRetryInitiateVoiceChat();return}" + LIMIT,
    ),
    # Before the state is cleared: remember the failed relay, who placed the call, and the call id.
    (
        SAVE,
        "n=" + S + "m_chatRoom,s=this.m_VoiceCallState,a=s.m_eState,i=a<8&&s.m_bInitiatedOneOnOneCall,"
        "o=a<8&&s.m_voiceChatID,v=this.m_PeerConnection?.v;"
        "v&&(a==5||a==7)&&(this.LogMsg(`(VoiceChat) No answer from relay `+v[0]),(this.m_dead??={})[v[0]]=performance.now()),"
        "this.EndVoiceChatInternal(!0),",
    ),
    # Retry sooner at first: 1 s up to the 6th failure, 5 s up to the 8th.
    ("r=e<1?250:e<3?1e3:e<5?5e3:e<10?1e4:", "r=e<1?250:e<6?1e3:e<8?5e3:e<10?1e4:"),
    (SCHEDULE, "this.m_ScheduledInitiate=i||t==0?"),
    # Accepted call: keep the call id and redo only the voice connection, without accepting twice.
    (
        ACCEPT,
        ACCEPT + "o?(s.m_voiceChatID=o,SetBackgroundTimeout(()=>{this.m_ScheduledInitiate=0,"
        "s.m_timeStartedConnecting=void 0,this.DispatchSetVoiceChatActive(!0),this.InitiateOneOnOneVoiceChat(t)},r)):",
    ),
] + SHORTER_V2

VERSIONS = {"v1": V1, "v2": V2}
PAD_AT = b"CheckConnection(){"
MARK = b"m_nFailuresThisInitiate<8){this.BackOff"
MARK_V2 = b"Skipping dead relay"


def version(data: bytes) -> str:
    if MARK not in data:
        return "original"
    return "v2" if MARK_V2 in data else "v1"


def patch(data: bytes, edits: list) -> bytes:
    out = data
    for old, new in edits:
        if out.count(old.encode()) != 1:
            raise SystemExit(f"Unknown Steam version, nothing changed. Found {out.count(old.encode())} times: {old[:80]}")
        out = out.replace(old.encode(), new.encode())
    room = len(data) - len(out)
    if room < 0 or out.count(PAD_AT) != 1:
        raise SystemExit(f"Cannot keep the file size (room {room}), nothing changed.")
    return out.replace(PAD_AT, PAD_AT + b" " * room)


def main() -> None:
    args = sys.argv[1:]
    if len(args) not in (2, 3) or args[0] not in ("status", "apply", "restore") or (args[2:] and (args[0] != "apply" or args[2] not in VERSIONS)):
        raise SystemExit(__doc__)
    mode, folder, wanted = args[0], pathlib.Path(args[1]), (args[2:] or ["v2"])[0]
    files = [f for f in folder.glob("chunk~*.js") if b"BackOffAndRetryInitiateVoiceChat(){" in f.read_bytes()]
    if len(files) != 1:
        raise SystemExit(f"Expected one voice chat file in {folder}, found {len(files)}.")
    f = files[0]
    bak = f.with_name(f.name + ".voicebak")
    data = f.read_bytes()
    now = version(data)
    if mode == "status":
        print(f"{now}: {f}")
        return
    if now == "original":
        original = data
    else:
        original = bak.read_bytes() if bak.exists() else b""
        if len(original) != len(data) or version(original) != "original":
            raise SystemExit("Backup is missing or does not match, nothing changed.")
    if mode == "restore":
        if now == "original":
            raise SystemExit("Not patched, nothing to restore.")
        f.write_bytes(original)
        bak.unlink()
        print("Restored", f)
        return
    new = patch(original, VERSIONS[wanted])
    assert len(new) == len(original) and version(new) == wanted
    if new == data:
        print(f"Already {wanted}: {f}")
        return
    if now == "original":
        bak.write_bytes(original)
    f.write_bytes(new)
    print(f"{now} -> {wanted}: {f}")


if __name__ == "__main__":
    main()
