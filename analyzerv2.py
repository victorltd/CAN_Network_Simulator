import streamlit as st
import pandas as pd
import cantools
import re
import plotly.express as px  

st.set_page_config(page_title="CAN Trace Analyzer", layout="wide")

# CSS for sober and automotive-aligned UI
st.markdown("""
<style>
    .reportview-container { background: #1e1e1e; color: #ffffff; }
    .trace-font { font-family: 'Courier New', Courier, monospace; font-size: 13px !important; color: #ffffff; }
    .stExpander { border: 1px solid #333333 !important; margin-bottom: -1px !important; background: #2e2e2e; color: #ffffff; }
    .stSidebar { background: #2e2e2e; color: #ffffff; }
    .stTabs { background: #1e1e1e; }
    .stTab { color: #ffffff; }
    body { color: #ffffff; }
    h1, h2, h3 { color: #ffffff; }
    .stButton button { background-color: #007bff; color: white; border: none; }
    .stButton button:hover { background-color: #0056b3; }
</style>
""", unsafe_allow_html=True)

st.title("📊 Offline Trace Analyzer")

# ---------------------------------------------------------
# 1. STATE MANAGEMENT (SESSION STATE)
# ---------------------------------------------------------
if 'data_loaded' not in st.session_state:
    st.session_state.data_loaded = False
    st.session_state.df = pd.DataFrame()
    st.session_state.db = None
    # We add trackers to know exactly which file is in RAM
    st.session_state.current_asc = None  
    st.session_state.current_dbc = None
# ---------------------------------------------------------
# 2. BACK-END FUNCTIONS (Cached for performance)
# ---------------------------------------------------------
@st.cache_data(show_spinner=False)
def process_automotive_logs(asc_content, dbc_content):
    db = cantools.database.load_string(dbc_content.decode("utf-8"))

    pattern = re.compile(
        r"^\s*(\d+\.\d+)\s+(\d+)\s+([0-9a-fA-F]+)x?\s+(Rx|Tx)\s+d\s+(\d+)\s+(.*)$", 
        re.MULTILINE
    )
    
    texto_asc = asc_content.decode("utf-8")
    matches = pattern.findall(texto_asc)

    if not matches:
        return pd.DataFrame(), db

    times, channels, ids, dirs, dlcs, payloads = zip(*matches)

    df = pd.DataFrame({
        "Time": pd.to_numeric(times),
        "Channel": pd.to_numeric(channels),
        "ID_Hex": [f"0x{i.upper()}" for i in ids],
        "ID_Int": [int(i, 16) for i in ids],
        "Dir": dirs, 
        "DLC": pd.to_numeric(dlcs),
        "Data": [bytes.fromhex(p.strip()) for p in payloads]
    })

    return df, db

@st.cache_data(show_spinner=False)
def extract_signal_series(_df, _db, message_id, signal_name, max_points=3000):
    df_filtered = _df[_df['ID_Int'] == message_id].copy()
    if df_filtered.empty:
        return pd.DataFrame()

    times = []
    values = []
    
    try:
        msg_def = _db.get_message_by_frame_id(message_id)
    except KeyError:
        return pd.DataFrame() 

    for _, row in df_filtered.iterrows():
        try:
            signals = _db.decode_message(message_id, row['Data'])
            if signal_name in signals:
                times.append(row['Time'])
                values.append(signals[signal_name])
        except Exception:
            continue
            
    res_df = pd.DataFrame({'Time': times, 'Value': values})
    
    total_points = len(res_df)
    if total_points > max_points:
        step = total_points // max_points
        res_df = res_df.iloc[::step].copy()
        res_df.attrs['downsampled'] = True
    else:
        res_df.attrs['downsampled'] = False
        
    res_df.attrs['unit'] = msg_def.get_signal_by_name(signal_name).unit or ""
    return res_df

# ---------------------------------------------------------
# 3. INPUT INTERFACE (SIDEBAR)
# ---------------------------------------------------------
st.sidebar.header("File Inputs")
dbc_upload = st.sidebar.file_uploader("DBC File", type=['dbc'])
asc_upload = st.sidebar.file_uploader("ASC Log", type=['asc'])

if dbc_upload and asc_upload:
    
    # LÓGICA DE INTERLOCK: Verifica se o usuário trocou os arquivos
    arquivos_mudaram = (dbc_upload.name != st.session_state.current_dbc) or (asc_upload.name != st.session_state.current_asc)
    
    if arquivos_mudaram:
        # Invalidate old data instantly to protect analysis
        st.session_state.data_loaded = False 
        st.sidebar.warning("⚠️ New files detected. Click 'Process Files' to update the database.")

    # The button is now the only way to authorize processing of new files
    if st.sidebar.button("Process Files", type="primary"):
        with st.spinner("Decoding network traffic..."):
            df_parsed, db_parsed = process_automotive_logs(asc_upload.getvalue(), dbc_upload.getvalue())
            
            # Atualiza a RAM com os dados novos
            st.session_state.df = df_parsed
            st.session_state.db = db_parsed
            st.session_state.data_loaded = True
            
            # Save the signature of the new files for future reference
            st.session_state.current_dbc = dbc_upload.name
            st.session_state.current_asc = asc_upload.name
            
            # Force the page to reload clean, removing the warning
            st.rerun() 
else:
    # If the user clicks 'X' to remove files, we clear the screen for security
    st.session_state.data_loaded = False
# ---------------------------------------------------------
# 4. VISUALIZATION LAYER (FRONT-END WITH TABS)
# ---------------------------------------------------------
if st.session_state.data_loaded and not st.session_state.df.empty:
    df = st.session_state.df
    db = st.session_state.db

    # Creation of Tabs
    tab_trace, tab_graph = st.tabs(["📝 Trace Window", "📈 Graphics Window"])

    # ==========================================
    # TAB 1: TRACE WINDOW
    # ==========================================
    with tab_trace:
        st.subheader("Raw Traffic Analysis")
        
        # Filters and Pagination of the Trace Window go to the Sidebar
        st.sidebar.divider()
        st.sidebar.subheader("Diagnostic Filters (Trace)")
        all_ids = sorted(df["ID_Hex"].unique())
        selected = st.sidebar.multiselect("Filter IDs", all_ids, default=all_ids)
        search = st.sidebar.text_input("Free Search (ID, Hex or Payload)", "")

        filtered = df[df["ID_Hex"].isin(selected)]

        if search.strip():
            search_lower = search.strip().lower()
            filtered = filtered[
                filtered["ID_Hex"].str.lower().str.contains(search_lower)
                | filtered["ID_Int"].astype(str).str.contains(search_lower)
                | filtered["Data"].apply(lambda d: search_lower in d.hex().lower())
            ]

        st.sidebar.divider()
        page_size = st.sidebar.selectbox("Frames per page", [100, 250, 500, 1000], index=0)
        total_frames = len(filtered)
        total_pages = max(1, (total_frames + page_size - 1) // page_size)
        page = st.sidebar.number_input("Page", min_value=1, max_value=total_pages, value=1, step=1)
        
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        page_df = filtered.iloc[start_idx:end_idx]

        st.sidebar.caption(f"Displaying {start_idx+1}-{min(end_idx, total_frames)} of {total_frames} filtered frames.")

        # Cabeçalho da tabela
        h_cols = st.columns([1, 0.8, 1.5, 0.5, 0.5, 3])
        h_cols[0].caption("Time")
        h_cols[1].caption("ID")
        h_cols[2].caption("Name")
        h_cols[3].caption("Dir")
        h_cols[4].caption("DLC")
        h_cols[5].caption("Data (Raw)")

        # Renderização dos frames
        for idx, f in page_df.iterrows():
            try:
                msg_def = db.get_message_by_frame_id(f['ID_Int'])
                name = msg_def.name
                signals = db.decode_message(f['ID_Int'], f['Data'])
            except Exception:
                name = "Unknown / No DBC"
                signals = None

            label = f"{f['Time']:10.6f} | {f['ID_Hex']:8} | {name:18} | {f['Dir']:2} | {f['DLC']:2} | {f['Data'].hex().upper()}"
            
            with st.expander(label):
                raw_bytes = ' '.join(f'{b:02X}' for b in f['Data'])
                st.markdown(f"**Raw Payload:** `{raw_bytes}`")
                
                if signals:
                    sig_data = []
                    for s_name, s_val in signals.items():
                        unit = msg_def.get_signal_by_name(s_name).unit or "-"
                        sig_data.append({"Signal": s_name, "Value": s_val, "Unit": unit})
                    st.dataframe(pd.DataFrame(sig_data), use_container_width=True, hide_index=True)
                else:
                    st.warning("No signals defined for this ID in the loaded DBC.")

    # ==========================================
    # TAB 2: GRAPHICS WINDOW
    # ==========================================
    with tab_graph:
        st.subheader("Physical Signals Analysis")
        
        col_msg, col_sig, col_plot = st.columns([1, 1, 3])
        
        with col_msg:
            log_ids = df['ID_Int'].unique()
            valid_msgs = []
            for msg in db.messages:
                if msg.frame_id in log_ids:
                    valid_msgs.append((msg.frame_id, msg.name))
            
            valid_msgs.sort(key=lambda x: x[1])
            
            selected_msg_name = st.selectbox(
                "1. Select Message (ECU)", 
                options=[m[1] for m in valid_msgs],
                index=0 if valid_msgs else None
            )

        with col_sig:
            if selected_msg_name:
                selected_msg_id = next(m[0] for m in valid_msgs if m[1] == selected_msg_name)
                msg_def = db.get_message_by_frame_id(selected_msg_id)
                
                signal_names = [sig.name for sig in msg_def.signals]
                selected_signal = st.selectbox("2. Select Signal", options=signal_names)
            else:
                selected_signal = None

        if selected_msg_name and selected_signal:
            with st.spinner(f"Extracting {selected_signal}..."):
                plot_df = extract_signal_series(df, db, selected_msg_id, selected_signal)
            
            if not plot_df.empty:
                unit = plot_df.attrs.get('unit', '')
                is_downsampled = plot_df.attrs.get('downsampled', False)
                
                fig = px.line(
                    plot_df, 
                    x='Time', 
                    y='Value', 
                    title=f"Temporal Evolution: {selected_signal}",
                    labels={'Value': f"{selected_signal} [{unit}]", 'Time': 'Time (s)'},
                    template="plotly_white"
                )
                
                fig.update_traces(line=dict(width=1.5), mode='lines+markers', marker=dict(size=3))
                fig.update_layout(margin=dict(l=20, r=20, t=40, b=20))
                
                st.plotly_chart(fig, use_container_width=True)
                
                if is_downsampled:
                    st.caption("⚠️ **Performance Warning:** Data has been downsampled to maintain chart fluidity.")
            else:
                st.warning("No decodable data found for this signal.")

else:
    st.info("Waiting for DBC and ASC file uploads in the sidebar to start analysis.")