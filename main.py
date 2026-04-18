from fastapi import FastAPI, Depends, HTTPException, Header, status
from fastapi.responses import StreamingResponse
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Float, Text, or_, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from pydantic import BaseModel
import datetime
import random
import csv
import io
from typing import Optional

# --- 1. CONFIGURATION ---
# Remplacez 'votre_mot_de_passe' par votre vrai mot de passe MySQL Ubuntu
SQLALCHEMY_DATABASE_URL = "mysql+pymysql://agro_user:votre_mot_de_passe@localhost/agro_db"
API_KEY_SECRET = "lucress_agro_2026_secret" # Votre clé de sécurité

engine = create_engine(SQLALCHEMY_DATABASE_URL, pool_recycle=3600)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# --- 2. MODÈLE DB ---
class DonneeAgricole(Base):
    __tablename__ = "collecte_agricole"
    id = Column(Integer, primary_key=True, index=True)
    producteur = Column(String(100), nullable=False)
    culture = Column(String(100), nullable=False)
    quantite = Column(Float, nullable=False)
    categorie = Column(String(100))
    parcelle_localisation = Column(String(200))
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    notes = Column(Text, nullable=True)
    date_collecte = Column(DateTime, default=datetime.datetime.utcnow)

Base.metadata.create_all(bind=engine)

# --- 3. SÉCURITÉ (Middleware simple) ---
def verify_api_key(x_api_key: str = Header(None)):
    if x_api_key != API_KEY_SECRET:
        raise HTTPException(status_code=401, detail="Accès refusé : Clé API invalide")
    return x_api_key

# --- 4. SCHÉMA ---
class CollecteCreate(BaseModel):
    producteur: str
    culture: str
    quantite: float
    categorie: str
    localisation: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    notes: Optional[str] = None
    class Config:
        from_attributes = True

app = FastAPI(title="AgroStat Secure API")

def get_db():
    db = SessionLocal()
    try: yield db
    finally: db.close()

# --- 5. ENDPOINTS ---

@app.get("/api/collecte/liste")
def liste(db: Session = Depends(get_db)):
    return db.query(DonneeAgricole).all()

@app.get("/api/collecte/analyse")
def analyse(db: Session = Depends(get_db)):
    g = db.query(func.count(DonneeAgricole.id).label("nb"), func.sum(DonneeAgricole.quantite).label("sum"), func.avg(DonneeAgricole.quantite).label("avg")).first()
    c = db.query(DonneeAgricole.culture, func.count(DonneeAgricole.id).label("nb"), func.sum(DonneeAgricole.quantite).label("tot")).group_by(DonneeAgricole.culture).all()
    return {"global": {"nb_enregistrements": g.nb or 0, "quantite_totale": round(g.sum or 0, 2), "moyenne_par_fiche": round(g.avg or 0, 2)},
            "details_par_culture": [{"culture": r.culture, "nombre": r.nb, "total_kg": round(r.tot, 2)} for r in c]}

@app.get("/api/collecte/search")
def chercher(query: str, db: Session = Depends(get_db)):
    return db.query(DonneeAgricole).filter(or_(DonneeAgricole.producteur.ilike(f"%{query}%"), DonneeAgricole.culture.ilike(f"%{query}%"))).all()

# --- ACTIONS PROTÉGÉES (Nécessitent la clé API) ---

@app.post("/api/collecte", status_code=201)
def creer(data: CollecteCreate, db: Session = Depends(get_db), auth: str = Depends(verify_api_key)):
    nouvelle = DonneeAgricole(producteur=data.producteur, culture=data.culture, quantite=data.quantite,
                               categorie=data.categorie, parcelle_localisation=data.localisation, 
                               latitude=data.latitude, longitude=data.longitude, notes=data.notes)
    db.add(nouvelle)
    db.commit()
    return {"id": nouvelle.id}

@app.put("/api/collecte/{id}")
def modifier(id: int, quantite: float = None, notes: str = None, db: Session = Depends(get_db), auth: str = Depends(verify_api_key)):
    item = db.query(DonneeAgricole).filter(DonneeAgricole.id == id).first()
    if not item: raise HTTPException(404)
    if quantite is not None: item.quantite = quantite
    if notes is not None: item.notes = notes
    db.commit()
    return {"status": "Mis à jour"}

@app.delete("/api/collecte/{id}")
def supprimer(id: int, db: Session = Depends(get_db), auth: str = Depends(verify_api_key)):
    item = db.query(DonneeAgricole).filter(DonneeAgricole.id == id).first()
    if not item: raise HTTPException(404)
    db.delete(item)
    db.commit()
    return {"status": "Supprimé"}

@app.get("/api/collecte/export/csv")
def export(db: Session = Depends(get_db)):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Producteur", "Culture", "Quantite"])
    for r in db.query(DonneeAgricole).all():
        writer.writerow([r.id, r.producteur, r.culture, r.quantite])
    output.seek(0)
    return StreamingResponse(output, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=export.csv"})