"""Production Streamlit app for Hugging Face Spaces and local deployment.

Fully refactored with:
- Stable st.chat_input() for typing
- Proper session_state management (messages, pipeline, memory)
- @st.cache_resource for model/pipeline loading
- Proper chat rendering with st.chat_message()
- Working sidebar buttons with unique keys
- Loading spinners during generation
- Comprehensive error handling
- Sidebar diagnostics
- Responsive full-width layout
"""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from assistant import resolve_model_id
from pipeline import AssistantPipeline, DEFAULT_SYSTEM_PROMPT


# ============================================================================
# CACHED RESOURCE LOADERS (Streamlit-safe, persistent across reruns)
# ============================================================================


@st.cache_resource
def load_pipeline() -> AssistantPipeline:
    """Load and cache the AssistantPipeline (with model) across Streamlit reruns.
    
    This is critical for:
    - HF Spaces cold start (avoid model reload every interaction)
    - Local deployment performance
    - Memory persistence
    """
    try:
        pipeline = AssistantPipeline()
        return pipeline
    except Exception as e:
        st.error(f"Failed to load pipeline: {str(e)}")
        raise


# ============================================================================
# SESSION STATE INITIALIZATION
# ============================================================================


def initialize_session_state() -> None:
    """Initialize session_state with required keys on first run."""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    
    if "pipeline" not in st.session_state:
        st.session_state.pipeline = load_pipeline()
    
    if "memory" not in st.session_state:
        st.session_state.memory = st.session_state.pipeline.memory
    
    if "conversation_reset" not in st.session_state:
        st.session_state.conversation_reset = False


# ============================================================================
# SIDEBAR UTILITIES
# ============================================================================


def render_sidebar() -> None:
    """Render sidebar with status, buttons, tools info, and diagnostics."""
    with st.sidebar:
        st.header("🤖 Assistant Status")
        
        # Model & Device Info
        model_id = resolve_model_id()
        is_space = bool(os.environ.get("SPACE_ID"))
        device_info = "🌐 Hugging Face Spaces (CPU)" if is_space else "💻 Local CPU"
        
        st.metric("Model", "Qwen2.5-0.5B")
        st.metric("Device", device_info)
        
        st.divider()
        
        # Control Buttons
        st.subheader("Controls")
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button(
                "🔄 Reset Chat",
                use_container_width=True,
                key="btn_reset_conversation"
            ):
                st.session_state.messages = []
                st.session_state.pipeline.reset()
                st.session_state.memory = st.session_state.pipeline.memory
                st.session_state.conversation_reset = True
                st.rerun()
        
        with col2:
            if st.button(
                "🗑️ Clear Logs",
                use_container_width=True,
                key="btn_clear_logs"
            ):
                st.session_state.pipeline.logger.clear()
                st.success("Logs cleared!")
        
        st.divider()
        
        # Available Tools
        st.subheader("📦 Available Tools")
        st.markdown(
            """
- **Calculator** — Eval expressions: `25 * 19`
- **Timestamp** — Current time: `current time`
- **Search** — Web search (placeholder)
            """
        )
        
        st.divider()
        
        # Diagnostics
        st.subheader("📊 Diagnostics")
        
        pipeline = st.session_state.pipeline
        memory = st.session_state.memory
        
        # Message count
        total_messages = len(st.session_state.messages)
        st.metric("Chat Messages", total_messages)
        
        # Memory info
        memory_turns = memory.turn_count if memory else 0
        st.metric("Memory Turns", memory_turns)
        
        # Runtime logs
        try:
            log_summary = pipeline.logger.summary()
            total_requests = log_summary.get("count", 0)
            avg_latency = log_summary.get("avg_latency_sec", 0)
            st.metric("Requests Logged", total_requests)
            st.metric("Avg Latency (s)", f"{avg_latency:.3f}")
        except Exception:
            st.metric("Requests Logged", "N/A")
        
        # Model path
        st.divider()
        st.caption(f"📁 Model: `{model_id}`")


# ============================================================================
# CHAT RENDERING
# ============================================================================


def render_chat_history() -> None:
    """Render all messages in session_state.messages using st.chat_message()."""
    for msg in st.session_state.messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        meta = msg.get("meta", None)
        
        with st.chat_message(role):
            # Render message content with markdown support
            st.markdown(content)
            
            # Render metadata if available
            if meta:
                st.caption(meta)


# ============================================================================
# MESSAGE PROCESSING & INFERENCE
# ============================================================================


def process_user_message(prompt: str) -> None:
    """Process user message through pipeline and update session_state."""
    from tools import detect_tools
    
    pipeline = st.session_state.pipeline
    
    # Add user message to chat history
    st.session_state.messages.append({
        "role": "user",
        "content": prompt
    })
    
    # Render user message immediately
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # Detect and display which tools will be used
    detected_tools = detect_tools(prompt)
    
    # Generate and render assistant response
    with st.chat_message("assistant"):
        try:
            # Build spinner message based on detected tools
            tool_msg = ""
            if detected_tools:
                tool_msg = f" (tools: {', '.join(detected_tools)})"
            
            with st.spinner(f"🔄 Running guardrails → memory → tools → model{tool_msg}..."):
                result = pipeline.handle(prompt)

            # Render response
            st.markdown(result.text)

            # Show which tools were used and display tool results for visibility
            if getattr(result, "tools_used", None):
                try:
                    st.info(f"Tools used: {', '.join(result.tools_used)}")
                except Exception:
                    pass

            # Show tool results in an expander for clarity
            try:
                if getattr(result, "tool_results", None):
                    from tools import format_tool_context

                    tool_context = format_tool_context(result.tool_results)
                    if tool_context:
                        # Auto-expand when web_search was used to surface retrievals
                        expanded = True if getattr(result, "tools_used", None) and "web_search" in result.tools_used else False
                        with st.expander("Tool Results", expanded=expanded):
                            st.markdown(tool_context)
            except Exception:
                pass
            
            # Build metadata footer
            meta_parts = [f"⏱️ {result.latency_sec:.3f}s"]
            
            if result.tools_used:
                meta_parts.append(f"🔧 Tools: {', '.join(result.tools_used)}")
            
            if result.refused:
                meta_parts.append("🚫 Request refused by safety layer")
            
            if result.safety_events:
                meta_parts.append(f"⚠️ Safety events: {len(result.safety_events)}")
            
            meta = " · ".join(meta_parts)
            st.caption(meta)
            
            # Add assistant response to chat history
            st.session_state.messages.append({
                "role": "assistant",
                "content": result.text,
                "meta": meta
            })
            
        except Exception as e:
            error_msg = f"⚠️ Error during generation: {str(e)}"
            st.error(error_msg)
            st.session_state.messages.append({
                "role": "assistant",
                "content": error_msg,
                "meta": "Error"
            })


# ============================================================================
# MAIN STREAMLIT APP
# ============================================================================


def run_streamlit() -> None:
    """Main Streamlit application entry point."""
    # Page config
    st.set_page_config(
        page_title="OSS Personal Assistant",
        page_icon="🤖",
        layout="wide",  # Full-width for better chat UX
        initial_sidebar_state="expanded",
    )
    
    # Initialize session state
    initialize_session_state()
    
    # Render sidebar
    render_sidebar()
    
    # Header
    col1, col2 = st.columns([1, 3])
    with col1:
        st.title("🤖 OSS Personal Assistant")
    
    model_id = resolve_model_id()
    is_space = bool(os.environ.get("SPACE_ID"))
    deployment = "Hugging Face Spaces (CPU)" if is_space else "Local Deployment"
    
    st.caption(
        f"Powered by **{model_id}** · {deployment} · "
        "Guardrails · Memory · Tools · Observability"
    )
    
    # Chat container
    st.divider()
    
    # Show conversation reset confirmation (if just reset)
    if st.session_state.conversation_reset:
        st.success("✅ Conversation cleared")
        st.session_state.conversation_reset = False
    
    # Render chat history
    render_chat_history()
    
    # Chat input (stable, non-blocking)
    prompt = st.chat_input(
        "Message the assistant...",
        key="chat_input_main"
    )
    
    # Process new message
    if prompt and prompt.strip():
        process_user_message(prompt.strip())


# ============================================================================
# CLI INTERFACE (for local testing without Streamlit)
# ============================================================================


def run_cli() -> None:
    """Command-line interface for testing without Streamlit."""
    import argparse

    from assistant import OSSAssistant

    parser = argparse.ArgumentParser(description="OSS Personal Assistant")
    parser.add_argument("--model", default=None, help="Override model ID or path")
    parser.add_argument("--device", default="-1", help="Device index (-1 for CPU)")
    args = parser.parse_args()

    device = int(args.device) if str(args.device).lstrip("-").isdigit() else args.device
    model_id = args.model or resolve_model_id()
    
    try:
        assistant = OSSAssistant(model_id=model_id, device=device)
        pipeline = AssistantPipeline(assistant=assistant)

        print("=" * 70)
        print("OSS Personal Assistant (CLI)")
        print("=" * 70)
        print(f"Model: {model_id}")
        print(f"Device: {device}")
        print("\nCommands: reset, exit, quit")
        print("-" * 70)
        
        while True:
            try:
                user_input = input("\n📝 You: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n👋 Goodbye.")
                break
            
            if not user_input:
                continue
            
            if user_input.lower() in {"exit", "quit"}:
                print("👋 Goodbye.")
                break
            
            if user_input.lower() == "reset":
                pipeline.reset()
                print("✅ Conversation cleared.")
                continue
            
            try:
                result = pipeline.handle(user_input)
                suffix = f" [tools: {', '.join(result.tools_used)}]" if result.tools_used else ""
                latency_str = f"{result.latency_sec:.3f}s"
                print(f"\n🤖 Assistant ({latency_str}{suffix}):\n{result.text}")
                # Print tool results for CLI visibility
                if getattr(result, "tool_results", None):
                    print("\n--- Tool Results ---")
                    for tr in result.tool_results:
                        status = "OK" if tr.success else "ERR"
                        print(f"[{status}] {tr.tool}: {tr.output}\n")
            except Exception as e:
                print(f"\n❌ Error: {str(e)}")
    
    except Exception as e:
        print(f"❌ Failed to initialize assistant: {str(e)}")
        raise


# ============================================================================
# STREAMLIT DETECTION & ENTRY POINT
# ============================================================================


def _is_streamlit_runtime() -> bool:
    """Detect if running under Streamlit."""
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        return get_script_run_ctx() is not None
    except Exception:
        return False


if _is_streamlit_runtime():
    run_streamlit()
elif __name__ == "__main__":
    run_cli()
