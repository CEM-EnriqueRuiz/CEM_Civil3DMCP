"""Civil 3D's profile for the shared service core (cem_mcp_service, CEMENGAL/CEM_Workspace#68).

The service, its guard, the identity, the relay and the bridge are cem_mcp_service's, which names no software. Every
name that says "civil3d", and every number that differs from another software's, is here.
"""

from cem_mcp_service.profile import SoftwareProfile

CIVIL3D = SoftwareProfile(
    key="civil3d",
    path_prefix="/civil3d",  # /civil3d/mcp and /civil3d/connect
    default_port=7447,
    server_name="cem-civil3dmcp",
    session_header="X-Cem-Civil3d-Session",
    vpn_only_code="civil3dmcp_vpn_only",
    sessions_tool="civil3d_sessions",
    use_session_tool="civil3d_use_session",
    sessions_tool_description=(
        "The Civil 3D windows you have connected to the Civil3DMCP service (read-only), one per Civil 3D where you signed "
        "in with the CEM_Civil3DMCP button: id, machine, process id, active drawing, and which one this connection is bound to. With "
        "several, bind one with civil3d_use_session before any other call."
    ),
    use_session_tool_description=(
        "Bind this connection to one of your connected Civil 3D windows (an id from civil3d_sessions): every later Civil "
        "3D call goes to it, and fails if that Civil 3D disconnects (never another one). Needed when you have several "
        "connected."
    ),
    url_env="CEM_CIVIL3DMCP_HUB_URL",
    session_env="CEM_CIVIL3DMCP_SESSION",
    default_url="https://vpn.cemengal.app/civil3d/mcp",
    user_folder=("Cemengal", "Civil3DMCP"),
    logger="cem_civil3d_mcp",
    app="Civil 3D",
    apps="Civil 3D windows",
    an_app="a Civil 3D",
    log_noun="civil3d",
    button="CEM_Civil3DMCP",
    sign_in="in Civil 3D, press CEM_Civil3DMCP (Cemengal tab, panel CEM_AI) and sign in",
    service_label="Civil3DMCP",
    mcp_label="Civil 3D MCP",
    max_sessions=8,
    call_timeout=360,  # over the plugin's own 300 s for a script (RoslynExecutor.Timeout)
    bridge_timeout=780,  # one whole call ahead of this one, and this one
    concurrent_calls=1,  # one call, one undo step
    # A write that timed out here goes on in Civil 3D and commits: nothing new enters until it answers.
    hold_after_timeout=True,
    max_message_bytes=16 * 1024 * 1024,
)
