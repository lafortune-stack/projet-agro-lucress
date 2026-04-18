import streamlit as st
import requests
import pandas as pd
import plotly.express as px

# --- CONFIGURATION ---
BASE_URL = "http://127.0.0.1:8000/api/collecte"
API_KEY = "lucress_agro_2026_secret"
HEADERS = {"X-API-KEY": API_KEY}

st.set_page_config(page_title="AgroStat Secure", layout="wide")

st.sidebar.title("🔐 AgroStat Administration")
menu = ["📊 Dashboard Public", "📝 Ajouter (Sécurisé)", "⚙️ Modifier/Supprimer"]
choice = st.sidebar.selectbox("Navigation", menu)

# --- PAGE 1 : DASHBOARD (LECTURE LIBRE) ---
if choice == "📊 Dashboard Public":
    st.title("📊 Analyses des Récoltes")
    stats = requests.get(f"{BASE_URL}/analyse").json()
    data_list = requests.get(f"{BASE_URL}/liste").json()
    
    if stats and data_list:
        c1, c2, c3 = st.columns(3)
        c1.metric("Collectes", stats['global']['nb_enregistrements'])
        c2.metric("Total (kg)", stats['global']['quantite_totale'])
        c3.metric("Moyenne (kg)", stats['global']['moyenne_par_fiche'])
        
        df = pd.DataFrame(data_list)
        st.dataframe(df[["id", "producteur", "culture", "quantite", "date_collecte"]], use_container_width=True)
        
        fig = px.pie(df, names="culture", values="quantite", title="Répartition par Culture")
        st.plotly_chart(fig, use_container_width=True)

# --- PAGE 2 : AJOUT (AVEC CLÉ API) ---
elif choice == "📝 Ajouter (Sécurisé)":
    st.title("📝 Saisie de nouvelle récolte")
    with st.form("form_add"):
        prod = st.text_input("Producteur")
        cult = st.text_input("Culture (ex: Banane)")
        qte = st.number_input("Quantité", min_value=0.0)
        loc = st.text_input("Localisation")
        if st.form_submit_button("Envoyer au serveur"):
            payload = {"producteur": prod, "culture": cult, "quantite": qte, "categorie": "Standard", "localisation": loc}
            # Envoi avec les HEADERS contenant la clé API
            res = requests.post(BASE_URL, json=payload, headers=HEADERS)
            if res.status_code == 201:
                st.success("Donnée enregistrée avec succès !")
            else:
                st.error("Erreur : Clé API invalide ou serveur injoignable.")

# --- PAGE 3 : MODIF/SUPPR (AVEC CLÉ API) ---
elif choice == "⚙️ Modifier/Supprimer":
    st.title("⚙️ Gestion des données")
    data = requests.get(f"{BASE_URL}/liste").json()
    if data:
        df = pd.DataFrame(data)
        selected_id = st.selectbox("Sélectionner l'ID", df["id"])
        
        col1, col2 = st.columns(2)
        with col1:
            new_qte = st.number_input("Modifier Quantité")
            if st.button("Mettre à jour"):
                res = requests.put(f"{BASE_URL}/{selected_id}", params={"quantite": new_qte}, headers=HEADERS)
                if res.status_code == 200: st.success("Mis à jour !")
        
        with col2:
            if st.button("🗑️ Supprimer l'entrée"):
                res = requests.delete(f"{BASE_URL}/{selected_id}", headers=HEADERS)
                if res.status_code == 200: 
                    st.warning("Supprimé !")
                    st.rerun()