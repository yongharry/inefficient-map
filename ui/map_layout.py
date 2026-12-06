from ui.rail_map import station_map

def search_requested(key, request, ready):
    import streamlit as st
    submitted = st.button("경로 찾기", key=key+"_button", disabled=not ready, type="primary")
    if submitted:
        st.session_state[key] = request
    elif st.session_state.get(key) != request or not ready:
        st.session_state.pop(key, None)
    return ready and st.session_state.get(key) == request


def reset_inputs():
    import streamlit as st
    version = st.session_state.get("picker_version", 0)
    for key in list(st.session_state):
        if key != "travel_mode":
            del st.session_state[key]
    st.session_state["picker_version"] = version + 1
