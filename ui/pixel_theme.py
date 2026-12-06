from pathlib import Path

def apply_theme():
    import streamlit as st
    css = Path(__file__).with_name("pixel.css").read_text(encoding="utf-8-sig")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)

def style_map(view):
    from branca.element import Element

    view.get_root().header.add_child(Element("""<style>
@import url("https://cdn.jsdelivr.net/npm/galmuri/dist/galmuri.css");
.leaflet-container .leaflet-control,.leaflet-popup-content-wrapper,.leaflet-tooltip{
 background:#FFFDF5;color:#26382D;border:2px solid #26382D;border-radius:0;
 box-shadow:4px 4px 0 #26382D;font-family:Galmuri11,"Malgun Gothic",monospace}
.leaflet-control-attribution{box-shadow:none!important;font-size:10px}
</style>"""))
    return view
