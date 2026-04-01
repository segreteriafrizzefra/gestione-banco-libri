import streamlit as st
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import pandas as pd
from io import BytesIO

# --- CONFIGURAZIONE PAGINA E STILE CSS ---
st.set_page_config(page_title="Gestione Banco Libri", page_icon="📚", layout="wide")

# CSS personalizzato per i colori dei tasti
st.markdown("""
    <style>
    /* Tasto VENDI (identificato dal tipo 'primary') */
    div.stButton > button[kind="primary"] {
        background-color: #90EE90 !important; /* Verde chiaro */
        color: black !important;
        border-radius: 10px;
        font-weight: bold;
        border: none;
        width: 100%;
    }
    div.stButton > button[kind="primary"]:hover {
        background-color: #32CD32 !important; /* Verde acceso al passaggio del mouse */
        color: white !important;
    }

    /* Tasto ANNULLA (identificato tramite l'attributo 'title' generato da 'help') */
    button[title="Clicca per annullare"] { 
        background-color: #FFEBEE !important; /* Rosso molto chiaro */
        color: #B71C1C !important; /* Testo rosso scuro */
        border: 1px solid #FFCDD2 !important;
        font-weight: bold;
        border-radius: 10px;
    }
    button[title="Clicca per annullare"]:hover {
        background-color: #FFCDD2 !important;
    }
    </style>
    """, unsafe_allow_html=True)

# --- MEMORIA SESSIONE ---
if 'ultima_vendita_riga' not in st.session_state:
    st.session_state['ultima_vendita_riga'] = None
if 'ultima_vendita_titolo' not in st.session_state:
    st.session_state['ultima_vendita_titolo'] = None

# --- CONNESSIONE GOOGLE SHEETS ---
scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]

# Controllo: siamo su Streamlit Cloud o sul PC locale?
import json
try:
    if "gcp_service_account" in st.secrets:
        # Siamo ONLINE: usiamo i segreti di Streamlit
        credenziali_dict = dict(st.secrets["gcp_service_account"])
        credenziali = ServiceAccountCredentials.from_json_keyfile_dict(credenziali_dict, scope)
    else:
        # Siamo SUL PC: usiamo il file locale
        credenziali = ServiceAccountCredentials.from_json_keyfile_name("credenziali.json", scope)
except Exception as e:
    # Se fallisce anche il file locale (magari manca) prova direttamente col file
    credenziali = ServiceAccountCredentials.from_json_keyfile_name("credenziali.json", scope)

client = gspread.authorize(credenziali)

try:
    foglio = client.open("InventarioLibri").sheet1
except Exception as e:
    st.error("Errore di connessione a Google Sheets.")
    st.stop()

# --- LOGICA APP ---
st.title("📚 Gestione Banco Libri")

tab_db, tab_cassa, tab_recap = st.tabs(["📝 Database Libri", "🛒 Pannello Vendite", "📊 Scarica Recap"])

# --- SCHEDA 1: DATABASE LIBRI ---
with tab_db:
    st.header("Inserisci Nuovo Libro")
    with st.form("form_aggiungi", clear_on_submit=True):
        titolo = st.text_input("Titolo*")
        autore = st.text_input("Autore")
        editore = st.text_input("Editore")
        c1, c2 = st.columns(2)
        with c1: copie = st.number_input("Copie Iniziali*", min_value=0, step=1)
        with c2: prezzo = st.number_input("Prezzo (€)", min_value=0.0, step=0.5, format="%.2f")
        if st.form_submit_button("Salva nel Database"):
            if titolo:
                foglio.append_row([titolo, autore, editore, copie, prezzo, 0])
                st.success(f"'{titolo}' aggiunto!")
            else: st.error("Titolo mancante")

# --- SCHEDA 2: PANNELLO VENDITE ---
with tab_cassa:
    st.header("Cassa Rapida")
    
    c1, c2 = st.columns([1, 2])
    with c1:
        if st.button("🔄 Aggiorna Lista"): st.rerun()
    with c2:
        if st.session_state['ultima_vendita_riga']:
            # TASTO ANNULLA (il parametro 'help' attiva il colore rosso tramite il CSS)
            if st.button(f"↩️ Annulla vendita: {st.session_state['ultima_vendita_titolo']}", help="Clicca per annullare"):
                r = st.session_state['ultima_vendita_riga']
                c_att = int(foglio.cell(r, 4).value)
                v_att = int(foglio.cell(r, 6).value)
                foglio.update_cell(r, 4, c_att + 1)
                foglio.update_cell(r, 6, max(0, v_att - 1))
                st.session_state['ultima_vendita_riga'] = None
                st.warning("Vendita annullata! Copia ripristinata nel magazzino.")
                st.rerun()

    tutti_i_dati = foglio.get_all_records()
    
    if not tutti_i_dati:
        st.info("Nessun libro nel database.")
    else:
        st.write("")
        
        # INTESTAZIONI COLONNE AGGIORNATE
        cols_header = st.columns([2, 1, 1, 1.5, 1.2])
        cols_header[0].write("**Titolo e Autore**")
        cols_header[1].write("**Prezzo**")
        cols_header[2].write("**Venduti**")
        cols_header[3].write("**Azione**")
        cols_header[4].write("**Rimanenti**")
        st.divider()

        # RIGHE DEI LIBRI
        for i, riga in enumerate(tutti_i_dati):
            r_idx = i + 2
            
            # 5 Colonne per la riga
            c_tit, c_prezzo, c_vend, c_btn, c_rim = st.columns([2, 1, 1, 1.5, 1.2])
            
            with c_tit: 
                # Solo titolo e autore
                st.markdown(f"**{riga['Titolo']}**<br><small>{riga['Autore']}</small>", unsafe_allow_html=True)
                
            with c_prezzo:
                # Nuova colonna prezzo
                st.write(f"€ {float(riga.get('Prezzo', 0)):.2f}")
                
            with c_vend: 
                st.write(f"📦 Venduti: {riga.get('Venduti', 0)}")
                
            with c_btn:
                # TASTO VENDI
                if st.button("VENDI 1 COPIA", key=f"v_{i}", disabled=(riga['Copie'] <= 0), type="primary"):
                    c_att = int(foglio.cell(r_idx, 4).value)
                    v_att = int(foglio.cell(r_idx, 6).value)
                    foglio.update_cell(r_idx, 4, c_att - 1)
                    foglio.update_cell(r_idx, 6, v_att + 1)
                    st.session_state['ultima_vendita_riga'] = r_idx
                    st.session_state['ultima_vendita_titolo'] = riga['Titolo']
                    st.rerun()
                    
            with c_rim:
                if riga['Copie'] <= 0: 
                    st.error("ESAURITO")
                else: 
                    st.info(f"{riga['Copie']} rimaste")
        
        st.divider()
        
        # --- BOTTONI FINALI ---
        col_rim, col_inc = st.columns(2)
        with col_rim:
            if st.button("📦 MOSTRA RIMANENZE TOTALI", use_container_width=True):
                riassunto = "\n".join([f"- {r['Titolo']}: {r['Copie']}" for r in tutti_i_dati])
                st.info(f"**Rimanenze:**\n{riassunto}")
        with col_inc:
            if st.button("💰 CALCOLA INCASSO TOTALE", use_container_width=True):
                totale_euro = sum(float(r.get('Venduti', 0)) * float(r.get('Prezzo', 0)) for r in tutti_i_dati)
                st.success(f"### Incasso Totale finora: € {totale_euro:.2f}")

# --- SCHEDA 3: SCARICA RECAP ---
with tab_recap:
    st.header("Report di Vendita Excel")
    st.write("Clicca sul pulsante qui sotto per generare un file Excel completo con i dati aggiornati.")

    if st.button("📊 Prepara file di Recap"):
        df = pd.DataFrame(tutti_i_dati)
        df['Incasso Lordo (€)'] = df['Venduti'] * df['Prezzo']
        df = df[['Titolo', 'Autore', 'Editore', 'Prezzo', 'Copie', 'Venduti', 'Incasso Lordo (€)']]
        df.columns = ['Titolo Libro', 'Autore', 'Casa Editrice', 'Prezzo Unitario (€)', 'Rimanenze', 'Copie Vendute', 'Incasso Totale (€)']

        def to_excel(df):
            output = BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='Recap Vendite')
            return output.getvalue()

        excel_data = to_excel(df)
        
        st.success("File pronto per il download!")
        st.download_button(
            label="📥 SCARICA EXCEL DI RECAP",
            data=excel_data,
            file_name="recap_vendite_banco.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )