"""Calculadora orientativa de fluidoterapia para caninos y felinos.

La aplicación separa mantenimiento, reposición del déficit y pérdidas
continuadas para que puedan pautarse con soluciones distintas si procede.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st
import unicodedata
import altair as alt


st.set_page_config(
    page_title="Calculadora de Fluidoterapia — AAHA 2024",
    page_icon="💧",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .block-container { max-width: 1300px; padding-top: 2.2rem; padding-bottom: 3rem; }
      h1 { letter-spacing: -0.04em; margin-bottom: 0.2rem; }
      [data-testid="stMetric"] {
          background: #ffffff; border: 1px solid #dbe4ef; border-radius: 14px;
          padding: 1rem 1.1rem; min-height: 128px;
      }
      [data-testid="stMetricLabel"] { color: #334155; font-weight: 650; }
      [data-testid="stMetricValue"] { color: #0f172a; }
      .component-note {
          border-left: 4px solid #0ea5e9; background: #f0f9ff; color: #0f172a;
          padding: 0.85rem 1rem; border-radius: 0 10px 10px 0; margin: 0.7rem 0 1rem 0;
      }
      .clinical-note {
          border-left: 4px solid #f59e0b; background: #fffbeb; color: #713f12;
          padding: 0.85rem 1rem; border-radius: 0 10px 10px 0; margin-top: 1rem;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


def calculate_maintenance(species: str, weight: float, method: str, patient_type: str) -> float:
    """Devuelve el mantenimiento estimado en mL/24 h con la fórmula elegida."""
    if method.startswith("60"):
        maintenance = 60 * weight if species == "Canino" else 40 * weight
    elif method.startswith("132"):
        maintenance = 132 * (weight**0.75) if species == "Canino" else 80 * (weight**0.75)
    else:
        maintenance = 30 * weight + 70

    if patient_type == "Pediátrico":
        maintenance *= 3 if species == "Canino" else 2.5
    return maintenance


def calculate_deficit(weight: float, dehydration: float) -> float:
    """Déficit estimado en mL a partir de peso y porcentaje de deshidratación."""
    return (dehydration / 100) * weight * 1000


def format_volume(value: float) -> str:
    return f"{value:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")


def format_cri_value(value: float) -> str:
    """Muestra hasta seis cifras significativas, sin ceros decimales superfluos."""
    return format(value, ".6g").replace(".", ",")


CRI_REFERENCE_SOURCES = {
    "wsava_pain": {
        "title": "WSAVA — 2022 Global Guidelines for the Recognition, Assessment and Treatment of Pain",
        "type": "Guía internacional de consenso",
        "updated": "Guía 2022 · publicada en 2023",
        "url": "https://onlinelibrary.wiley.com/doi/10.1111/jsap.13566",
    },
    "recover_cpr": {
        "title": "RECOVER — 2024 CPR Guidelines for Dogs and Cats",
        "type": "Consenso internacional basado en revisión sistemática y metodología GRADE",
        "updated": "Publicadas en junio de 2024",
        "url": "https://onlinelibrary.wiley.com/doi/10.1111/vec.13391",
    },
    "acvim_mitral": {
        "title": "ACVIM Consensus Statement — Myxomatous Mitral Valve Disease in Dogs",
        "type": "Consenso ACVIM (nivel de evidencia bajo para esta recomendación)",
        "updated": "Publicado en 2019",
        "url": "https://academic.oup.com/jvim/article/33/3/1127/8448111",
    },
    "methadone_review": {
        "title": "Incorporating methadone into companion animal anesthesia and analgesic protocols: A narrative review",
        "type": "Revisión narrativa revisada por pares; no es un consenso",
        "updated": "Publicado en 2023",
        "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC10581351/",
    },
    "septic_peritonitis_review": {
        "title": "Perioperative management of septic peritonitis in small animals: A review",
        "type": "Revisión clínica revisada por pares; no es un consenso",
        "updated": "Publicado en enero de 2026",
        "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC12810469/",
    },
    "propofol_spc": {
        "title": "Ficha técnica oficial veterinaria — Propofol 10 mg/mL",
        "type": "Ficha técnica regulatoria de medicamento veterinario",
        "updated": "Revisada en marzo de 2024",
        "url": "https://www.vmd.defra.gov.uk/productinformationdatabase/files/QRD_Documents/QRD-Auth_2543398.PDF",
    },
    "merck_pressors": {
        "title": "Merck Veterinary Manual — Initial Triage and Resuscitation of Small Animal Emergency Patients",
        "type": "Manual clínico de consulta",
        "updated": "Actualizado en abril de 2026",
        "url": "https://www.merckvetmanual.com/emergency-medicine-and-critical-care/evaluation-and-initial-treatment-of-small-animal-emergency-patients/initial-triage-and-resuscitation-of-small-animal-emergency-patients",
    },
    "merck_pressors_es": {
        "title": "Manual de veterinaria de Merck — Triaje inicial y resucitación de urgencia en pequeños animales",
        "type": "Manual clínico de consulta",
        "updated": "Actualizado en abril de 2026",
        "url": "https://www.merckvetmanual.com/es-us/medicina-de-urgencia-y-cuidados-intensivos/evaluaci%C3%B3n-y-tratamiento-inicial-de-pacientes-de-urgencias-en-peque%C3%B1os-animales/triaje-inicial-y-resucitaci%C3%B3n-de-urgencia-en-peque%C3%B1os-animales",
    },
    "merck_analgesics": {
        "title": "Merck Veterinary Manual — Analgesics Used in Animals",
        "type": "Manual clínico de consulta",
        "updated": "Actualizado en septiembre de 2024",
        "url": "https://www.merckvetmanual.com/therapeutics/pain-assessment-and-management/analgesics-used-in-animals",
    },
    "merck_cardio_therapy": {
        "title": "Merck Veterinary Manual — Principles of Therapy of Cardiovascular Disease in Animals",
        "type": "Manual clínico de consulta",
        "updated": "Actualizado en mayo de 2025",
        "url": "https://www.merckvetmanual.com/circulatory-system/cardiovascular-system-introduction/principles-of-therapy-of-cardiovascular-disease-in-animals",
    },
    "merck_prokinetics": {
        "title": "Merck Veterinary Manual — Gastrointestinal Prokinetic Drugs Used in Monogastric Animals",
        "type": "Manual clínico de consulta",
        "updated": "Consulta: noviembre de 2026",
        "url": "https://www.merckvetmanual.com/pharmacology/systemic-pharmacotherapeutics-of-the-digestive-system/gastrointestinal-prokinetic-drugs-used-in-monogastric-animals",
    },
    "acvim_htn": {
        "title": "ACVIM Consensus Statement — Systemic Hypertension in Dogs and Cats",
        "type": "Consenso ACVIM",
        "updated": "Publicado en 2018",
        "url": "https://academic.oup.com/jvim/article/32/6/1803/8471027",
    },
    "hydralazine_cases": {
        "title": "Evaluation of presentation, treatment and outcome in hypertensive emergency in dogs and cats: 15 cases",
        "type": "Serie clínica retrospectiva revisada por pares",
        "updated": "Publicado en 2022",
        "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC9796549/",
    },
    "acvim_seizures": {
        "title": "ACVIM Consensus Statement — Status Epilepticus and Cluster Seizures in Dogs and Cats",
        "type": "Consenso ACVIM con recomendaciones graduadas",
        "updated": "Publicado en 2024",
        "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC10800221/",
    },
    "midazolam_seizure_study": {
        "title": "Continuous rate infusion of midazolam as emergent treatment for seizures in dogs",
        "type": "Estudio clínico retrospectivo revisado por pares",
        "updated": "Publicado en 2020",
        "url": "https://doi.org/10.1111/jvim.15993",
    },
    "diazepam_seizure_study": {
        "title": "Constant rate infusion of diazepam or propofol for canine cluster seizures or status epilepticus",
        "type": "Estudio clínico retrospectivo revisado por pares",
        "updated": "Publicado en 2022",
        "url": "https://doi.org/10.3389/fvets.2022.1005948",
    },
    "tranexamic_dog_study": {
        "title": "Effects of intravenous tranexamic acid in healthy adult dogs",
        "type": "Estudio farmacocinético y farmacodinámico revisado por pares",
        "updated": "Publicado en 2015",
        "url": "https://doi.org/10.1111/vec.12319",
    },
    "aminocaproic_dog_study": {
        "title": "The effect of ε-aminocaproic acid in severely thrombocytopenic dogs",
        "type": "Estudio clínico prospectivo con controles históricos revisado por pares",
        "updated": "Publicado en 2024",
        "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC10937475/",
    },
    "famotidine_cri_study": {
        "title": "Evaluation of the effect of a famotidine continuous rate infusion on intragastric pH in healthy dogs",
        "type": "Ensayo aleatorizado cruzado revisado por pares",
        "updated": "Publicado en 2018",
        "url": "https://doi.org/10.1111/jvim.15558",
    },
    "metoclopramide_pk_study": {
        "title": "Bolus and infusions of metoclopramide: insights on benefits and risks from pharmacokinetic modelling",
        "type": "Reanálisis farmacocinético y modelización en perros revisado por pares",
        "updated": "Publicado en 2026",
        "url": "https://pubmed.ncbi.nlm.nih.gov/42178715/",
    },
}

# Catálogo inicial de referencias publicadas para CRI en perros y gatos.
# Mantiene el contexto por especie/indicación y no rellena la dosis prescrita.
CRI_DOSE_REFERENCES = [
    {
        "aliases": ["hidralazina", "hydralazine"],
        "species": "Canino",
        "regimen": "Tras carga IV de 0,1 mg/kg: 1,5–5 µg/kg/min IV CRI.",
        "context": "Opción parenteral descrita por el consenso ACVIM para hipertensión sistémica en perros. La evidencia clínica veterinaria es limitada; titular con monitorización continua de presión arterial y valorar respuesta y perfusión.",
        "source": "acvim_htn",
    },
    {
        "aliases": ["hidralazina", "hydralazine"],
        "species": "Canino / Felino",
        "regimen": "En una serie de urgencias hipertensivas, 2 perros/gatos recibieron CRI de 1–5 µg/kg/min tras una carga de hidralazina.",
        "context": "Serie retrospectiva pequeña; no establece eficacia comparativa ni una pauta universal. La publicación señala que la evidencia clínica veterinaria es escasa.",
        "source": "hydralazine_cases",
    },
    {
        "aliases": ["acido tranexamico", "tranexamic acid", "tranexamato"],
        "species": "Canino",
        "regimen": "10 mg/kg IV de carga, seguido de 10 mg/kg/h IV CRI durante 3 h.",
        "context": "En estudio farmacocinético/farmacodinámico de perros sanos, esta pauta fue tolerada, pero los efectos antifibrinolíticos en TEG fueron inconsistentes. No demuestra beneficio clínico ni valida su uso rutinario en trauma.",
        "source": "tranexamic_dog_study",
    },
    {
        "aliases": ["acido aminocaproico", "aminocaproic acid", "aminocaproato", "epsilon aminocaproico"],
        "species": "Canino",
        "regimen": "En un estudio clínico: 100 mg/kg IV en 15 min, seguido de 400 mg/kg/24 h (16,7 mg/kg/h) IV CRI.",
        "context": "Estudio prospectivo pequeño con controles históricos en perros con trombocitopenia grave. Aumentó la fuerza del coágulo, pero no redujo transfusiones, estancia ni mortalidad; no se recomienda como tratamiento rutinario. Considerar solo en contexto especializado de hemorragia grave.",
        "source": "aminocaproic_dog_study",
    },
    {
        "aliases": ["midazolam"],
        "species": "Canino",
        "regimen": "Estudio clínico retrospectivo: mediana 0,3 mg/kg/h IV CRI (rango observado 0,1–2,5 mg/kg/h).",
        "context": "Para estatus epiléptico o convulsiones en racimo resistentes al tratamiento inicial. El rango es el observado en un estudio, no una dosis universal; el consenso ACVIM recomienda midazolam IV CRI en perros y requiere monitorización intensiva.",
        "source": "midazolam_seizure_study",
    },
    {
        "aliases": ["midazolam"],
        "species": "Felino",
        "regimen": "El consenso ACVIM recomienda midazolam IV CRI como benzodiacepina de elección; no establece una tasa felina universal en el texto principal.",
        "context": "La recomendación para gatos tiene evidencia inferior a la canina. No extrapolar automáticamente la dosis canina; requiere un protocolo veterinario de urgencias y monitorización intensiva.",
        "source": "acvim_seizures",
    },
    {
        "aliases": ["diazepam"],
        "species": "Canino",
        "regimen": "0,5 mg/kg/h IV CRI, pauta empleada en un estudio clínico retrospectivo de convulsiones en perros.",
        "context": "Para convulsiones en racimo o estatus epiléptico resistentes al tratamiento inicial. ACVIM recomienda considerar midazolam antes que diazepam, y advierte que diazepam se adsorbe al plástico y es fotosensible: línea dedicada, preparación inmediata y protección de la luz.",
        "source": "diazepam_seizure_study",
    },
    {
        "aliases": ["famotidina", "famotidine"],
        "species": "Canino",
        "regimen": "1 mg/kg IV de carga, seguido de 8 mg/kg/día (0,333 mg/kg/h) en CRI.",
        "context": "Ensayo cruzado aleatorizado en 9 perros Beagle sanos: la CRI elevó el pH gástrico más que famotidina IV cada 12 h. Es un resultado farmacodinámico en perros sanos, no demuestra mejoría clínica en pacientes enfermos.",
        "source": "famotidine_cri_study",
    },
    {
        "aliases": [
            "metoclopramida", "metoclopramide", "metoclopramida clorhidrato",
            "metoclopramide hydrochloride", "metoclopramide hcl", "primperan",
        ],
        "species": "Canino",
        "regimen": "Modelización de infusión: 1–2 mg/kg/día (0,042–0,083 mg/kg/h) IV. El modelo estima cargas de 0,05 mg/kg para 1 mg/kg/día y 0,1 mg/kg para 2 mg/kg/día.",
        "context": "Reanálisis farmacocinético y modelización basado en datos de perros; no es un ensayo clínico de eficacia. Descarta obstrucción, hemorragia o perforación gastrointestinal. No extrapolar la pauta modelada a gatos.",
        "source": "metoclopramide_pk_study",
    },
    {
        "aliases": [
            "metoclopramida", "metoclopramide", "metoclopramida clorhidrato",
            "metoclopramide hydrochloride", "metoclopramide hcl", "primperan",
        ],
        "species": "Felino",
        "regimen": "0,01–0,02 mg/kg/h IV en infusión continua.",
        "context": "Rango de manual clínico; no es una pauta validada por el estudio farmacocinético de 2026, que se hizo en perros. Descarta obstrucción, hemorragia o perforación gastrointestinal; el efecto antiemético puede ser limitado en gatos.",
        "source": "merck_prokinetics",
    },
    {
        "aliases": ["nora", "norepinefrina", "noradrenalina", "noraadrenalina", "norepinephrine", "noradrenaline"],
        "species": "Canino / Felino",
        "regimen": "0,05–2 µg/kg/min IV CRI.",
        "context": "Soporte vasopresor en pacientes pequeños; la fuente indica usar tras valorar/reponer adecuadamente el volumen intravascular, iniciar en el extremo bajo y titular con monitorización de presión y perfusión.",
        "source": "merck_pressors",
    },
    {
        "aliases": ["nora", "norepinefrina", "noradrenalina", "noraadrenalina", "norepinephrine", "noradrenaline"],
        "species": "Canino / Felino",
        "regimen": "0,1–1 µg/kg/min IV CRI.",
        "context": "Referencia para shock séptico asociado a peritonitis séptica, tras reponer el volumen intravascular. La revisión indica que no hay consensos específicos para peritonitis séptica en perros y gatos; no extrapolar este rango a otras causas de shock.",
        "source": "septic_peritonitis_review",
    },
    {
        "aliases": ["dopamina", "dopamine"],
        "species": "Canino / Felino",
        "regimen": "5–20 µg/kg/min IV CRI.",
        "context": "Opción presora para soporte de presión arterial; titular a la respuesta y vigilar perfusión de órganos y arritmias.",
        "source": "merck_pressors",
    },
    {
        "aliases": ["adrenalina", "epinefrina", "epinephrine"],
        "species": "Canino / Felino",
        "regimen": "0,125–2 µg/kg/min IV CRI.",
        "context": "Opción presora en pacientes pequeños; la indicación y titulación dependen del cuadro clínico.",
        "source": "merck_pressors",
    },
    {
        "aliases": ["fenilefrina", "phenylephrine"],
        "species": "Canino / Felino",
        "regimen": "1–3 µg/kg/min IV CRI.",
        "context": "Opción presora en pacientes pequeños; monitorizar presión arterial y perfusión.",
        "source": "merck_pressors",
    },
    {
        "aliases": ["vasopresina", "vasopressina", "vasopressin"],
        "species": "Canino / Felino",
        "regimen": "0,5–5 mUI/kg/min IV CRI.",
        "context": "Opción presora en pacientes pequeños; la fuente informa la dosis en miliunidades.",
        "source": "merck_pressors",
    },
    {
        "aliases": ["dobutamina", "dobutamine"],
        "species": "Canino",
        "regimen": "1–15 µg/kg/min IV CRI.",
        "context": "Referencia para enfermedad cardiovascular; otra referencia de urgencias presenta un rango distinto para hipotensión/shock.",
        "source": "merck_cardio_therapy",
    },
    {
        "aliases": ["dobutamina", "dobutamine"],
        "species": "Felino",
        "regimen": "0,5–5 µg/kg/min IV CRI.",
        "context": "Referencia para enfermedad cardiovascular; otra referencia de urgencias presenta un rango distinto para hipotensión/shock.",
        "source": "merck_cardio_therapy",
    },
    {
        "aliases": ["dobutamina", "dobutamine"],
        "species": "Canino",
        "regimen": "2–20 µg/kg/min IV CRI; dosis inicial indicada: 2–5 µg/kg/min.",
        "context": "Referencia en triaje y soporte de presión arterial para pacientes de urgencias; requiere titulación y monitorización.",
        "source": "merck_pressors",
    },
    {
        "aliases": ["dobutamina", "dobutamine"],
        "species": "Felino",
        "regimen": "1–5 µg/kg/min IV CRI.",
        "context": "Referencia de urgencias para gatos con miocardiopatía dilatada.",
        "source": "merck_pressors_es",
    },
    {
        "aliases": ["furosemida", "furosemide"],
        "species": "Canino",
        "regimen": "0,25–1 mg/kg/h IV CRI.",
        "context": "Referencia de tratamiento agudo de enfermedad cardiovascular; la fuente también describe cargas intermitentes y manejo a largo plazo.",
        "source": "merck_cardio_therapy",
    },
    {
        "aliases": ["furosemida", "furosemide"],
        "species": "Canino",
        "regimen": "Tras carga IV de 2 mg/kg: 0,66–1 mg/kg/h IV CRI hasta que disminuya el distrés respiratorio o por un máximo de 4 h.",
        "context": "Consenso ACVIM para perros con enfermedad mitral en estadio D y fallo cardiaco refractario. La recomendación tiene nivel de evidencia bajo; la carga no se calcula en este apartado.",
        "source": "acvim_mitral",
    },
    {
        "aliases": ["furosemida", "furosemide"],
        "species": "Felino",
        "regimen": "0,25–0,6 mg/kg/h IV CRI.",
        "context": "Referencia de tratamiento agudo de enfermedad cardiovascular; la fuente también describe cargas intermitentes y manejo a largo plazo.",
        "source": "merck_cardio_therapy",
    },
    {
        "aliases": ["nitroprusiato", "nitroprusiato de sodio", "sodium nitroprusside", "nitroprusside"],
        "species": "Canino",
        "regimen": "Inicio: 1 µg/kg/min IV CRI; titular cada 15–30 min hasta 10–15 µg/kg/min como máximo.",
        "context": "Referencia cardiovascular para vasodilatación aguda; la fuente indica no administrar en bolo y limitar el tratamiento a 24–48 h.",
        "source": "merck_cardio_therapy",
    },
    {
        "aliases": ["nitroprusiato", "nitroprusiato de sodio", "sodium nitroprusside", "nitroprusside"],
        "species": "Felino",
        "regimen": "Inicio: 1 µg/kg/min IV CRI; titular hasta 3 µg/kg/min si es necesario.",
        "context": "Referencia cardiovascular para vasodilatación aguda; la fuente indica no administrar en bolo y limitar el tratamiento a 24–48 h.",
        "source": "merck_cardio_therapy",
    },
    {
        "aliases": ["esmolol"],
        "species": "Canino / Felino",
        "regimen": "10–200 µg/kg/min IV CRI si es necesario, tras bolo IV lento de 0,1–0,5 mg/kg.",
        "context": "Referencia cardiovascular; el cálculo CRI no incluye el bolo y requiere monitorización y titulación clínica.",
        "source": "merck_cardio_therapy",
    },
    {
        "aliases": ["lidocaina", "lidocaine", "lignocaina", "lignocaine"],
        "species": "Canino",
        "regimen": "20–50 µg/kg/min IV CRI; el cuadro también describe una dosis de carga de 1–2 mg/kg IV.",
        "context": "Referencia analgésica para perros; la dosis de carga no se calcula en este apartado.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["lidocaina", "lidocaine", "lignocaina", "lignocaine"],
        "species": "Felino",
        "regimen": "La fuente indica que no se recomienda como CRI en gatos.",
        "context": "Merck advierte que los gatos son sensibles a los efectos sobre el sistema nervioso central y cardiovascular.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["lidocaina", "lidocaine", "lignocaina", "lignocaine"],
        "species": "Canino",
        "regimen": "25–80 µg/kg/min IV CRI tras una dosis de carga.",
        "context": "Referencia para tratamiento de arritmias; la dosis de carga no se calcula en este apartado.",
        "source": "merck_cardio_therapy",
    },
    {
        "aliases": ["lidocaina", "lidocaine", "lignocaina", "lignocaine"],
        "species": "Felino",
        "regimen": "10–20 µg/kg/min IV CRI si es eficaz, tras una dosis de carga.",
        "context": "Referencia para arritmias; la fuente recomienda una dosis menor por la sensibilidad de los gatos a los efectos sobre el sistema nervioso central.",
        "source": "merck_cardio_therapy",
    },
    {
        "aliases": ["amiodarona", "amiodarone"],
        "species": "Canino",
        "regimen": "Infusión IV inicial de 2–5 mg/kg durante 30–60 min; después 0,8 mg/kg/h durante 6 h y luego 0,5 mg/kg/h.",
        "context": "Referencia cardiovascular para arritmias. Es un esquema escalonado de infusión, no una dosis única; verificar formulación y monitorización ECG/hemodinámica.",
        "source": "merck_cardio_therapy",
    },
    {
        "aliases": ["procainamida", "procainamide"],
        "species": "Canino",
        "regimen": "25–40 µg/kg/min IV CRI tras un bolo IV lento titulado al efecto.",
        "context": "Referencia para arritmias; la dosis de carga no se calcula en este apartado.",
        "source": "merck_cardio_therapy",
    },
    {
        "aliases": ["fentanilo", "fentanyl"],
        "species": "Canino",
        "regimen": "0,01 mg/kg IV de carga, seguido de 0,01 mg/kg/h IV CRI.",
        "context": "Referencia analgésica; la fuente advierte del inicio retardado de la analgesia con parche transdérmico.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["fentanilo", "fentanyl"],
        "species": "Canino",
        "regimen": "2–5 µg/kg IV de carga, seguido de 3–6 µg/kg/h IV CRI.",
        "context": "Guía WSAVA para analgesia en perros; puede requerir titulación individual. El rango difiere de algunos manuales clínicos.",
        "source": "wsava_pain",
    },
    {
        "aliases": ["ketamina", "ketamine"],
        "species": "Canino / Felino",
        "regimen": "2–10 µg/kg/min IV CRI; la guía describe un bolo inicial de 0,2–0,5 mg/kg y uso perioperatorio de hasta 72 h.",
        "context": "Guía de dolor perioperatorio. La tasa se ajusta al procedimiento y respuesta clínica; los rangos más altos se usan durante cirugía y se reducen después.",
        "source": "wsava_pain",
    },
    {
        "aliases": ["dexmedetomidina", "dexmedetomidine"],
        "species": "Canino / Felino",
        "regimen": "1 µg/kg/h IV CRI; los estudios citados la preceden con una carga de 1–2 µg/kg.",
        "context": "Rango investigado para sedación/analgesia perioperatoria. La guía destaca cambios hemodinámicos relevantes y que suele reservarse a pacientes que puedan tolerarlos.",
        "source": "wsava_pain",
    },
    {
        "aliases": ["lidocaina", "lidocaine", "lignocaina", "lignocaine"],
        "species": "Canino",
        "regimen": "Se han estudiado 50 µg/kg/min IV CRI; la guía señala que las tasas varían entre estudios.",
        "context": "Uso perioperatorio analgésico/anestésico. Considerar el efecto ahorrador de anestésico inhalado; cautela al combinar con bloqueos de anestésico local.",
        "source": "wsava_pain",
    },
    {
        "aliases": ["lidocaina", "lidocaine", "lignocaina", "lignocaine"],
        "species": "Felino",
        "regimen": "No establece una tasa universal de CRI; uso controvertido y con cautela por riesgo de depresión hemodinámica.",
        "context": "La guía describe evidencia limitada y efectos hemodinámicos negativos en estudios felinos; no extrapolar la dosis canina.",
        "source": "wsava_pain",
    },
    {
        "aliases": ["esmolol"],
        "species": "Canino / Felino",
        "regimen": "50 µg/kg/min IV CRI, tras 0,5 mg/kg IV/IO durante 3–5 min.",
        "context": "Uso exclusivo en RCP para ritmos desfibrilables que persisten tras la primera desfibrilación; no es una pauta general para otras indicaciones.",
        "source": "recover_cpr",
    },
    {
        "aliases": ["fentanilo", "fentanyl"],
        "species": "Felino",
        "regimen": "0,01 mg/kg IV de carga, seguido de 0,01 mg/kg/h IV CRI.",
        "context": "Referencia analgésica; la carga no se calcula en este apartado.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["fentanilo", "fentanyl"],
        "species": "Felino",
        "regimen": "1–3 µg/kg IV de carga, seguido de 2–3 µg/kg/h IV CRI.",
        "context": "Guía WSAVA para analgesia en gatos; puede requerir titulación individual. El rango difiere de algunos manuales clínicos.",
        "source": "wsava_pain",
    },
    {
        "aliases": ["ketamina", "ketamine"],
        "species": "Canino",
        "regimen": "0,5–1 mg/kg IV de carga, seguido de 0,12–0,6 mg/kg/h IV CRI.",
        "context": "Adjunto analgésico; la fuente indica que puede ser neurotóxica por vía epidural o intratecal.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["ketamina", "ketamine"],
        "species": "Felino",
        "regimen": "0,5–1 mg/kg IV de carga, seguido de 0,1–0,6 mg/kg/h IV CRI.",
        "context": "Adjunto analgésico; la fuente indica que puede ser neurotóxica por vía epidural o intratecal.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["dexmedetomidina", "dexmedetomidine"],
        "species": "Canino",
        "regimen": "0,001–0,002 mg/kg IV de carga, seguido de 0,0007–0,001 mg/kg/h IV CRI.",
        "context": "Adjunto analgésico con efectos sedantes y cardiovasculares importantes.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["dexmedetomidina", "dexmedetomidine"],
        "species": "Felino",
        "regimen": "0,5 µg/kg IV de carga, seguido de 0,5 µg/kg/h IV CRI.",
        "context": "Adjunto analgésico; consultar la fuente para efectos cardiovasculares y otros contextos de uso.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["maropitant", "maropitante"],
        "species": "Canino",
        "regimen": "1 mg/kg IV durante 1–2 min, seguido de 0,03 mg/kg/h IV CRI.",
        "context": "La fuente advierte que la inyección IV rápida puede causar hipotensión grave.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["maropitant", "maropitante"],
        "species": "Felino",
        "regimen": "1 mg/kg IV durante 1–2 min, seguido de 0,1 mg/kg/h IV CRI.",
        "context": "La fuente advierte que la inyección IV rápida puede causar hipotensión grave.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["butorfanol", "butorphanol"],
        "species": "Canino",
        "regimen": "0,2 mg/kg IV de carga, seguido de 0,1–0,24 mg/kg/h IV CRI.",
        "context": "La fuente indica una duración corta del efecto y señala que la dosis puede reducirse en perros con mutación ABCB1-1Delta.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["butorfanol", "butorphanol"],
        "species": "Felino",
        "regimen": "0,2–0,4 mg/kg IV de carga, seguido de 0,1–0,24 mg/kg/h IV CRI.",
        "context": "Referencia analgésica para gatos; consulta la fuente para la información adicional del fármaco.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["buprenorfina", "buprenorphine"],
        "species": "Canino / Felino",
        "regimen": "0,005–0,01 mg/kg IV de carga, seguido de 0,002–0,004 mg/kg/h IV CRI.",
        "context": "La referencia corresponde a la formulación inyectable de 0,3 mg/mL; no confundir con formulaciones concentradas de acción prolongada.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["hidromorfona", "hydromorphone"],
        "species": "Canino",
        "regimen": "0,025–0,05 mg/kg IV de carga, seguido de 0,03 mg/kg/h IV CRI.",
        "context": "Referencia analgésica para perros.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["hidromorfona", "hydromorphone"],
        "species": "Felino",
        "regimen": "0,025 mg/kg IV de carga, seguido de 0,01–0,05 mg/kg/h IV CRI.",
        "context": "Referencia analgésica para gatos.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["metadona", "methadone"],
        "species": "Canino",
        "regimen": "0,1–0,2 mg/kg IV de carga, seguido de 0,12 mg/kg/h IV CRI.",
        "context": "Tabla de referencia analgésica de Merck para perros. Una revisión clínica de 2023 describe 0,2 mg/kg IV de carga y 0,1 mg/kg/h en perros, con ajuste por respuesta.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["metadona", "methadone"],
        "species": "Canino",
        "regimen": "0,2 mg/kg IV de carga, seguido de 0,1 mg/kg/h IV CRI.",
        "context": "Revisión narrativa clínica para analgesia en perros; basada en literatura limitada, no en un consenso. No presentar como dosis establecida para gatos.",
        "source": "methadone_review",
    },
    {
        "aliases": ["metadona", "methadone"],
        "species": "Felino",
        "regimen": "0,1–0,2 mg/kg IV de carga, seguido de 0,12 mg/kg/h IV CRI.",
        "context": "Rango de manual clínico para gatos. La revisión clínica de 2023 citada para perros no establece una tasa CRI felina.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["propofol"],
        "species": "Canino",
        "regimen": "0,2–0,4 mg/kg/min IV CRI para mantenimiento anestésico; hasta 0,6 mg/kg/min durante periodos cortos según respuesta.",
        "context": "Ficha técnica oficial. Es mantenimiento de anestesia general, no una pauta analgésica; exige anestesia y monitorización cardiorrespiratoria.",
        "source": "propofol_spc",
    },
    {
        "aliases": ["propofol"],
        "species": "Felino",
        "regimen": "0,1–0,3 mg/kg/min IV CRI para mantenimiento anestésico, ajustada a respuesta individual.",
        "context": "Ficha técnica oficial. Es mantenimiento de anestesia general, no una pauta analgésica; la exposición prolongada puede retrasar la recuperación, especialmente en gatos.",
        "source": "propofol_spc",
    },
    {
        "aliases": ["morfina", "morphine"],
        "species": "Canino",
        "regimen": "0,3–0,5 mg/kg IV (administrada lentamente) de carga, seguido de 0,1–1 mg/kg/h IV CRI.",
        "context": "La fuente advierte que la administración IV rápida puede causar excitación del sistema nervioso central.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["morfina", "morphine"],
        "species": "Felino",
        "regimen": "0,1–0,25 mg/kg IV de carga, seguido de 0,05–0,1 mg/kg/h IV CRI.",
        "context": "La fuente advierte que la administración IV rápida puede causar excitación y que puede producir hipertermia en gatos.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["alfentanilo", "alfentanil"],
        "species": "Canino",
        "regimen": "0,5–1 µg/kg IV de carga, seguido de 0,5–1 µg/kg/min IV CRI.",
        "context": "Opioide de acción muy corta; la fuente lo describe como CRI para alcanzar efecto.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["alfentanilo", "alfentanil"],
        "species": "Felino",
        "regimen": "5–10 µg/kg IV de carga, seguido de 0,8–1 µg/kg/min IV CRI.",
        "context": "Opioide de acción muy corta; la fuente lo describe como CRI para alcanzar efecto.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["remifentanilo", "remifentanil"],
        "species": "Canino",
        "regimen": "1 µg/kg IV de carga, seguido de 0,1–0,3 µg/kg/min IV CRI.",
        "context": "La fuente señala su duración de acción extremadamente corta.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["remifentanilo", "remifentanil"],
        "species": "Canino",
        "regimen": "6–12 µg/kg/h IV CRI; la guía no especifica bolo.",
        "context": "Referencia WSAVA para analgesia; la dosis puede ajustarse según efecto y necesidad anestésica.",
        "source": "wsava_pain",
    },
    {
        "aliases": ["remifentanilo", "remifentanil"],
        "species": "Felino",
        "regimen": "2,5 µg/kg IV de carga, seguido de 0,2–0,4 µg/kg/min IV CRI.",
        "context": "La fuente señala su duración de acción extremadamente corta.",
        "source": "merck_analgesics",
    },
    {
        "aliases": ["remifentanilo", "remifentanil"],
        "species": "Felino",
        "regimen": "4–6 µg/kg/h IV CRI; la guía no especifica bolo.",
        "context": "Referencia WSAVA para analgesia; la dosis puede ajustarse según efecto y necesidad anestésica.",
        "source": "wsava_pain",
    },
    {
        "aliases": ["sufentanilo", "sufentanil"],
        "species": "Canino / Felino",
        "regimen": "0,5–1 µg/kg IV lentamente de carga, seguido de 0,5–1 µg/kg/h IV CRI.",
        "context": "Referencia analgésica para perros y gatos.",
        "source": "merck_analgesics",
    },
]


def normalize_drug_name(value: str) -> str:
    """Normaliza acentos y mayúsculas para buscar nombres habituales de fármacos."""
    return "".join(
        character
        for character in unicodedata.normalize("NFKD", value.casefold().strip())
        if not unicodedata.combining(character)
    )


st.markdown('<div id="calculadora-fluidoterapia"></div>', unsafe_allow_html=True)
st.title("💧 Calculadora de Fluidoterapia")
st.caption("AAHA 2024 · Herramienta clínica orientativa para caninos y felinos. La decisión y la reevaluación corresponden al veterinario responsable.")
st.markdown(
    "**Accesos directos a los apartados:** "
    "[Fluidoterapia](#calculadora-fluidoterapia) · [Suplementación IV de KCl](#potasio-kcl) · "
    "[Cálculo de CRI](#cri-calculo) · [Curva de glucosa](#curva-glucosa) · "
    "[Apoyo renal](#apoyo-renal) · [Hematología y coagulación](#hematologia-coagulacion) · "
    "[Gases arteriales y venosos](#interpretacion-gases)"
)

with st.sidebar:
    st.header("Datos del paciente")
    species = st.selectbox("Especie", ["Canino", "Felino"])
    patient_type = st.selectbox("Tipo de paciente", ["Adulto", "Pediátrico"])
    weight = st.number_input("Peso (kg)", min_value=0.01, value=10.0, format="%.2f")

    plan_type = st.selectbox(
        "Tipo de plan",
        ["Mantenimiento", "Reposición (rehidratación)", "Shock (resucitación)"],
        help="La reposición muestra por separado el déficit y el mantenimiento; shock se presenta como bolos.",
    )

    st.divider()
    st.subheader("Mantenimiento")
    maintenance_method = st.selectbox(
        "Método de cálculo",
        [
            "60 mL/kg/día (Perro) / 40 mL/kg/día (Gato)",
            "132 × BW^0.75 (Perro) / 80 × BW^0.75 (Gato)",
            "30 × BW + 70 (mL/día)",
        ],
    )
    maintenance_window_hours = st.number_input(
        "Ventana del plan de mantenimiento (horas)", min_value=1, max_value=48, value=24
    )

    st.divider()
    st.subheader("Reposición y pérdidas")
    dehydration_present = st.checkbox("Deshidratación/hipovolemia identificada", key="fluid_dehydration_present")
    dehydration = st.slider(
        "Porcentaje de deshidratación estimado (%)", 0.0, 30.0, 0.0, step=0.5,
        disabled=not dehydration_present,
        help="Se habilita al marcar deshidratación/hipovolemia. Si no hay déficit identificado, se mantiene en 0%.",
    )
    replacement_hours = st.select_slider(
        "Reponer el déficit en", options=[6, 8, 12, 18, 24, 36, 48], value=24, format_func=lambda value: f"{value} h"
    )
    sensible_losses_daily = st.number_input("Pérdidas sensibles estimadas (mL/24 h)", min_value=0.0, value=0.0)
    insensible_losses_daily = st.number_input("Pérdidas insensibles estimadas (mL/24 h)", min_value=0.0, value=0.0)

    st.divider()
    st.subheader("Bolos y venoclisis")
    bolus_ml_per_kg = st.number_input(
        "Bolo por kg (mL/kg)", min_value=1.0, max_value=50.0,
        value=20.0 if species == "Canino" else 10.0, step=0.5,
    )
    bolus_repeats = st.number_input("Número de bolos", min_value=1, max_value=5, value=1)
    bolus_time_minutes = st.number_input("Duración de cada bolo (min)", min_value=1, max_value=60, value=15)
    venous_set = st.selectbox("Equipo de venoclisis", ["Macrogoteo 20 gtt/mL", "Macrogoteo 10 gtt/mL", "Microgoteo 60 gtt/mL"])

    with st.expander("ℹ️ Métodos de mantenimiento — AAHA 2024"):
        st.markdown(
            """
            **Adultos — AAHA 2024**

            - **Perro:** 60 mL/kg/día
            - **Gato:** 40 mL/kg/día
            - **Perro:** 132 × BW<sup>0,75</sup> mL/día
            - **Gato:** 80 × BW<sup>0,75</sup> mL/día
            - **Perro y gato:** 30 × BW (kg) + 70 mL/día *(estimación rápida)*

            **Pediatría — Tabla 9 (AAHA)**

            - 🐶 Cachorro: **3 × dosis adulta**
            - 🐱 Gatito: **2,5 × dosis adulta**
            - Administrar como mantenimiento durante **24 h** y ajustar según el paciente.

            La reposición del déficit, las pérdidas continuadas, los bolos y la elección de solución requieren reevaluación clínica.
            [Consultar la Tabla 9 de AAHA](https://www.aaha.org/resources/2024-aaha-fluid-therapy-guidelines-for-dogs-and-cats/section-3-fluids-for-replacement-and-maintenance/)
            """,
            unsafe_allow_html=True,
        )


with st.expander("Calculadora de fluidoterapia y bolos", expanded=False):
    drop_factor = 20 if "20" in venous_set else 10 if "10" in venous_set else 60
    maintenance_daily = calculate_maintenance(species, weight, maintenance_method, patient_type)
    maintenance_rate = maintenance_daily / 24
    deficit_ml = calculate_deficit(weight, dehydration)
    losses_daily = sensible_losses_daily + insensible_losses_daily
    losses_rate = losses_daily / 24

    if plan_type == "Reposición (rehidratación)":
        plan_hours = float(replacement_hours)
    elif plan_type == "Mantenimiento":
        plan_hours = float(maintenance_window_hours)
    else:
        plan_hours = float(bolus_time_minutes * int(bolus_repeats) / 60)

    replacement_rate = deficit_ml / float(replacement_hours)
    replacement_plan_ml = deficit_ml

    # Para que el total combinado sea coherente, todos sus componentes usan la
    # misma ventana: la elegida para reponer el déficit.
    combined_hours = float(replacement_hours)
    combined_maintenance_ml = maintenance_rate * combined_hours
    combined_losses_ml = losses_rate * combined_hours
    combined_plan_ml = combined_maintenance_ml + replacement_plan_ml + combined_losses_ml
    combined_rate = maintenance_rate + replacement_rate + losses_rate

    # Los bolos se calculan y muestran siempre como una intervención separada.
    # No se incorporan al total de mantenimiento/rehidratación.
    single_bolus_ml = bolus_ml_per_kg * weight
    bolus_total_ml = single_bolus_ml * int(bolus_repeats)
    single_bolus_hours = float(bolus_time_minutes) / 60
    single_bolus_rate = single_bolus_ml / single_bolus_hours
    single_bolus_gtt_minute = (single_bolus_rate / 60) * drop_factor
    bolus_seconds_per_drop = 60 / single_bolus_gtt_minute if single_bolus_gtt_minute > 0 else None

    if plan_type == "Shock (resucitación)":
        bolus_rate = bolus_total_ml / plan_hours
        title = "Plan de resucitación: bolos"
        included_components = "Los bolos se administran y reevaluan aparte. El total combinado continuo se muestra como referencia y no incluye los bolos."
    elif plan_type == "Mantenimiento":
        title = f"Plan de mantenimiento · {int(plan_hours)} h"
        included_components = f"El total combinado muestra mantenimiento + déficit + pérdidas durante {int(combined_hours)} h. Decide clínicamente qué componentes pautar."
    else:
        title = f"Plan combinado de rehidratación · {int(plan_hours)} h"
        included_components = "El total combinado incluye mantenimiento, reposición de déficit y pérdidas continuadas en la misma ventana temporal."

    total_ml_per_kg_hour = combined_rate / weight
    total_gtt_minute = (combined_rate / 60) * drop_factor
    seconds_per_drop = 60 / total_gtt_minute if total_gtt_minute > 0 else None

    st.subheader(title)
    st.markdown(f'<div class="component-note">{included_components}</div>', unsafe_allow_html=True)

    component_columns = st.columns(4)
    component_columns[0].metric(
        "Mantenimiento",
        f"{format_volume(combined_maintenance_ml)} mL",
        f"{format_volume(maintenance_rate)} mL/h · {format_volume(maintenance_daily)} mL/24 h",
    )
    component_columns[1].metric(
        "Reposición de déficit",
        f"{format_volume(replacement_plan_ml)} mL",
        f"{format_volume(replacement_rate)} mL/h · en {replacement_hours} h",
    )
    component_columns[2].metric(
        "Pérdidas continuadas",
        f"{format_volume(combined_losses_ml)} mL",
        f"{format_volume(losses_rate)} mL/h · {format_volume(losses_daily)} mL/24 h",
    )
    component_columns[3].metric(
        "Total combinado",
        f"{format_volume(combined_plan_ml)} mL",
        f"{format_volume(combined_rate)} mL/h · en {replacement_hours} h",
    )

    if plan_type == "Shock (resucitación)":
        st.info(f"Bolo acumulado: {format_volume(bolus_total_ml)} mL en {format_volume(plan_hours)} h ({format_volume(bolus_rate)} mL/h).")

    st.subheader("Velocidades y administración")
    detail_columns = st.columns(4)
    detail_columns[0].metric("Mantenimiento", f"{format_volume(maintenance_rate)} mL/h")
    detail_columns[1].metric("Reposición", f"{format_volume(replacement_rate)} mL/h")
    detail_columns[2].metric("Total combinado", f"{format_volume(combined_rate)} mL/h")
    detail_columns[3].metric("Velocidad de goteo", f"{format_volume(total_gtt_minute)} gtt/min")

    st.subheader("Bolos de resucitación")
    st.caption("Se calculan aparte y no se suman al plan de mantenimiento o rehidratación. Reevaluar tras cada bolo antes de repetirlo.")
    bolus_columns = st.columns(4)
    bolus_columns[0].metric("Bolo individual", f"{format_volume(single_bolus_ml)} mL", f"{format_volume(bolus_ml_per_kg)} mL/kg")
    bolus_columns[1].metric("Número de bolos", f"{int(bolus_repeats)}", f"Total: {format_volume(bolus_total_ml)} mL")
    bolus_columns[2].metric("Velocidad por bolo", f"{format_volume(single_bolus_rate)} mL/h", f"Durante {int(bolus_time_minutes)} min")
    bolus_columns[3].metric("Goteo por bolo", f"{format_volume(single_bolus_gtt_minute)} gtt/min", f"{format_volume(bolus_seconds_per_drop)} s/gota")

    with st.expander("Ver detalle técnico", expanded=False):
        table = pd.DataFrame(
            [
                {"Componente": "Mantenimiento", "Volumen en el plan (mL)": combined_maintenance_ml, "Velocidad (mL/h)": maintenance_rate, "Destino sugerido": "Solución de mantenimiento, si procede"},
                {"Componente": "Reposición del déficit", "Volumen en el plan (mL)": replacement_plan_ml, "Velocidad (mL/h)": replacement_rate, "Destino sugerido": "Solución de reposición, si procede"},
                {"Componente": "Pérdidas continuadas", "Volumen en el plan (mL)": combined_losses_ml, "Velocidad (mL/h)": losses_rate, "Destino sugerido": "Según pérdidas medidas/estimadas"},
                {"Componente": "Total combinado", "Volumen en el plan (mL)": combined_plan_ml, "Velocidad (mL/h)": combined_rate, "Destino sugerido": "Suma de mantenimiento, déficit y pérdidas"},
                {"Componente": "Bolo de resucitación (aparte)", "Volumen en el plan (mL)": single_bolus_ml, "Velocidad (mL/h)": single_bolus_rate, "Destino sugerido": "No incluido en el total; reevaluar antes de repetir"},
            ]
        )
        st.dataframe(
            table.style.format({"Volumen en el plan (mL)": "{:.1f}", "Velocidad (mL/h)": "{:.1f}"}),
            width="stretch",
            hide_index=True,
        )
        st.markdown(f"- **Total:** {format_volume(total_ml_per_kg_hour)} mL/kg/h")
        st.markdown(f"- **Equipo:** {drop_factor} gtt/mL · **goteo total:** {format_volume(total_gtt_minute)} gtt/min")
        st.markdown(f"- **Segundos por gota:** {format_volume(seconds_per_drop)}" if seconds_per_drop else "- **Segundos por gota:** no aplicable")

    warnings = []
    if patient_type == "Pediátrico" and weight > 10:
        warnings.append("Paciente marcado como pediátrico con peso elevado: confirmar edad, estado y pauta.")
    renal_overload = bool(st.session_state.get("renal_volume_overload", False))
    renal_oliguria = bool(st.session_state.get("renal_oliguria", False))
    renal_hyperkalemia = bool(st.session_state.get("renal_high_potassium", False))
    renal_context = st.session_state.get("renal_context", "")
    if renal_overload or renal_oliguria:
        warnings.append("La evaluación renal marca oliguria/anuria o posible sobrecarga: no uses el total combinado ni repitas bolos como una pauta automática. Prioriza balance estricto y reevaluación veterinaria.")
    elif renal_context in {"LRA / cambio agudo", "Agudización de ERC"}:
        warnings.append("La evaluación renal indica LRA/cambio agudo: los volúmenes calculados son referencias matemáticas y requieren prescripción hospitalaria individual con reevaluación frecuente.")
    if renal_hyperkalemia:
        warnings.append("La evaluación renal marca hiperpotasemia: el cálculo de fluidos no selecciona solución ni corrige una emergencia electrolítica; valorar ECG y tratamiento dirigido.")
    if plan_type != "Shock (resucitación)":
        reference_rate = 5 if species == "Canino" else 4
        if total_ml_per_kg_hour > reference_rate:
            warnings.append("La tasa total es elevada: reevaluar perfusión, pérdidas, comorbilidades y objetivo clínico.")
    if plan_type == "Mantenimiento" and dehydration > 0:
        warnings.append("El total combinado incluye el déficit como referencia; confirma si la reposición está indicada para este paciente.")

    if warnings:
        st.subheader("Avisos clínicos")
        for warning in warnings:
            st.warning(warning)

    st.markdown(
        "<div class='clinical-note'><strong>Uso clínico:</strong> esta herramienta no sustituye la valoración del paciente ni la monitorización. Ajusta el plan según perfusión, diuresis, electrolitos, glucemia, pérdidas y respuesta a la fluidoterapia.</div>",
        unsafe_allow_html=True,
    )

    if "reeval_history" not in st.session_state:
        st.session_state.reeval_history = []

    with st.expander("Historial de reevaluaciones", expanded=False):
        if st.session_state.reeval_history:
            st.dataframe(pd.DataFrame(st.session_state.reeval_history), width="stretch", hide_index=True)
        else:
            st.caption("Todavía no hay reevaluaciones registradas en esta sesión.")

st.markdown('<div id="potasio-kcl"></div>', unsafe_allow_html=True)
with st.expander("Suplementación intravenosa de KCl", expanded=False):
    st.divider()
    st.header("Suplementación intravenosa de KCl")
    st.caption("Método principal: pauta AAHA en mEq/kg/h convertida según el ritmo real de la bolsa. La tabla de mEq/L queda disponible como referencia secundaria; el módulo no selecciona el ritmo clínico.")
    with st.container():
        st.warning("KCl IV concentrado puede causar arritmia o muerte si se administra rápido o en bolo. Nunca administrar en bolo; mezclar completamente la bolsa, usar bomba y controlar K/ECG según gravedad. No usar estos cálculos sin supervisión veterinaria y diuresis evaluada.")
        k_col1, k_col2 = st.columns(2)
        with k_col1:
            k_serum = st.number_input("Potasio sérico (mmol/L; numéricamente igual a mEq/L)", min_value=0.0, value=0.0, step=0.1, key="iv_k_serum")
            k_schedule = st.selectbox(
                "Tabla orientativa",
                ["AAHA 2024 · dosis por kg/h", "Tabla adjunta · mEq KCl/L y velocidad máxima", "Tabla complementaria · dosis de K (mEq/kg/h)"],
                key="iv_k_schedule",
            )
            table_kcl_add_mEq_L = None
            table_vmax_mlkg_h = None
            if k_schedule == "AAHA 2024 · dosis por kg/h":
                if k_serum <= 0:
                    k_rate_default = 0.0
                elif k_serum < 2.0:
                    k_rate_default = 0.5
                elif k_serum <= 2.5:
                    k_rate_default = 0.35
                elif k_serum <= 3.0:
                    k_rate_default = 0.225
                elif k_serum <= 3.5:
                    k_rate_default = 0.125
                else:
                    k_rate_default = 0.05
                st.caption("AAHA 2024, dosis orientativas: <2,0: 0,5; 2,0–2,5: 0,3–0,4; 2,6–3,0: 0,2–0,25; 3,1–3,5: 0,1–0,15; >3,5: 0,05 mEq/kg/h.")
                st.caption("La misma tabla muestra concentraciones de ejemplo a 60 mL/kg/día en un perro de 10 kg (25 mL/h): 200; 120–160; 80–100; 40–60; y 20 mEq/L, respectivamente. No son concentraciones universales: esta calculadora deriva la concentración del ritmo real introducido.")
            elif k_schedule == "Tabla complementaria · dosis de K (mEq/kg/h)":
                if k_serum <= 0:
                    k_rate_default = 0.0
                elif k_serum > 3.5:
                    k_rate_default = 0.075
                elif k_serum >= 3.2:
                    k_rate_default = 0.175
                elif k_serum >= 3.0:
                    k_rate_default = 0.0
                else:
                    k_rate_default = 0.45
                st.caption("La foto indica 3,5–5,5: 0,05–0,1; 3,0–3,5: 0,15–0,2; <3,2: 0,4–0,5 mEq/kg/h. Entre 3,0 y <3,2 los rangos se solapan; no se asigna automáticamente una dosis.")
            else:
                k_rate_default = 0.0
                if 0 < k_serum < 2.0:
                    table_kcl_add_mEq_L, table_vmax_mlkg_h = 80.0, 6.0
                elif 2.1 <= k_serum <= 2.5:
                    table_kcl_add_mEq_L, table_vmax_mlkg_h = 60.0, 8.0
                elif 2.6 <= k_serum <= 3.0:
                    table_kcl_add_mEq_L, table_vmax_mlkg_h = 40.0, 12.0
                elif 3.1 <= k_serum <= 3.5:
                    table_kcl_add_mEq_L, table_vmax_mlkg_h = 30.0, 18.0
                elif 3.6 <= k_serum <= 5.0:
                    table_kcl_add_mEq_L, table_vmax_mlkg_h = 20.0, 25.0
                if table_kcl_add_mEq_L is None:
                    st.warning("La tabla adjunta no define una fila para este valor de K (incluye un hueco entre 2,0 y 2,1 mmol/L). No se selecciona una concentración automáticamente.")
                else:
                    st.metric("KCl indicado por tabla para cada litro", f"{table_kcl_add_mEq_L:.0f} mEq/L", f"Velocidad máxima: {table_vmax_mlkg_h:.0f} mL/kg/h")
                    st.caption("La tabla adjunta especifica concentración de KCl añadida por litro y velocidad máxima; no prescribe administrar la solución a esa velocidad. La preparación se calcula directamente para el volumen final elegido. Comprueba el K que ya contiene la solución base.")
            if k_schedule != "Tabla adjunta · mEq KCl/L y velocidad máxima":
                if k_schedule == "AAHA 2024 · dosis por kg/h" and 2.0 <= k_serum <= 3.5:
                    st.metric("Punto medio calculado del rango AAHA", f"{k_rate_default:.3f} mEq/kg/h", f"K sérico {k_serum:.1f} mmol/L")
                    st.caption("El valor mostrado es el punto medio aritmético del intervalo AAHA; no una dosis única prescrita por la guía. Confirma el punto del rango apropiado para el paciente.")
                else:
                    st.metric("Aporte de K de referencia", f"{k_rate_default:.3f} mEq/kg/h", f"Según K sérico {k_serum:.1f} mmol/L · {k_schedule}")
                use_manual_k_rate = st.checkbox("Introducir otro ritmo indicado en la prescripción", key="iv_k_manual_override")
                if use_manual_k_rate:
                    k_auto_signature = (k_schedule, round(float(k_serum), 3))
                    if st.session_state.get("_iv_k_auto_signature") != k_auto_signature:
                        st.session_state["iv_k_rate_manual"] = float(k_rate_default)
                        st.session_state["_iv_k_auto_signature"] = k_auto_signature
                    k_rate = st.number_input("Aporte total de K prescrito (mEq/kg/h)", min_value=0.0, max_value=0.5, value=float(k_rate_default), step=0.01, format="%.3f", key="iv_k_rate_manual", help="Se actualiza con el potasio sérico mientras uses este modo. No superar 0,5 mEq/kg/h.")
                else:
                    k_rate = float(k_rate_default)
            else:
                k_rate = 0.0
            limit_total_fluids = st.checkbox(
                "Limitar el ritmo total incluyendo otros fluidos",
                key="iv_k_limit_total_fluids",
                help="Activa esta opción para reservar parte del límite a otras infusiones continuas que recibe el paciente."
            )
            if limit_total_fluids:
                max_total_fluid_rate = st.number_input(
                    "Límite máximo de todas las infusiones (mL/h)",
                    min_value=0.0, value=0.5, step=0.1, key="iv_k_max_total_rate"
                )
                other_fluid_rate = st.number_input(
                    "Ritmo conjunto de los otros fluidos/CRI (mL/h)",
                    min_value=0.0, value=0.0, step=0.1, key="iv_k_other_fluid_rate",
                    help="Suma de las demás soluciones continuas que entran al paciente."
                )
                k_fluid_rate = max_total_fluid_rate - other_fluid_rate
                if k_fluid_rate > 0:
                    st.info(f"Ritmo disponible para la bolsa con KCl: **{k_fluid_rate:.3g} mL/h**. La suma de esta bolsa y las otras infusiones no superará {max_total_fluid_rate:.3g} mL/h.")
                else:
                    st.error("Los otros fluidos ya alcanzan o superan el límite total; no queda ritmo disponible para una bolsa adicional con KCl.")
            else:
                k_fluid_rate = st.number_input(
                    "Ritmo de infusión de la bolsa completa (mL/h)",
                    min_value=0.0, value=0.0, step=1.0, key="iv_k_fluid_rate",
                    help="Introduce el ritmo real de la bomba para toda la bolsa ya preparada; no es el ritmo ni el volumen de KCl."
                )
        with k_col2:
            k_bag_ml = st.number_input("Volumen final de bolsa (mL)", min_value=1.0, value=250.0, step=10.0, key="iv_k_bag_ml")
            k_stock = st.number_input("Concentración de KCl (mEq/mL)", min_value=0.0, value=2.0, step=0.1, key="iv_k_stock")
            k_base_solution = st.selectbox(
                "Solución base para completar el volumen final",
                ["Suero fisiológico 0,9% (SSF)", "Ringer lactato", "Otra solución (indicar K)"]
            )
            if k_base_solution.startswith("Suero fisiológico"):
                k_base = 0.0
            elif k_base_solution == "Ringer lactato":
                k_base = 4.0
            else:
                k_base = st.number_input("Potasio de la solución base (mEq/L; según etiqueta)", min_value=0.0, value=0.0, step=0.5, key="iv_k_base_manual")
            st.caption("Se usa 0 mEq/L para SSF y 4 mEq/L para Ringer lactato; comprueba siempre la etiqueta del producto. [Composición estándar de Ringer lactato (Baxter)](https://www.baxterpi.com/pi-pdf/Lactated_Ringers_Injection_%2BViaflex_PI.pdf).")
            k_access = st.selectbox("Acceso de infusión", ["Vía periférica", "Vía central"], key="iv_k_access")
            peripheral_high_conc_confirmed = False
            if k_access == "Vía periférica":
                max_k_concentration = 60.0
                st.caption("La app señala >60 mEq/L como concentración que requiere cautela y verificación del protocolo local para vía periférica. [Referencia clínica sobre concentraciones periféricas](https://todaysveterinarypractice.com/wp-content/uploads/sites/4/2018/03/TVP-2018-0304_Waddle_Fluid-Therapy-Part-2_03.pdf).")
                if k_schedule == "Tabla adjunta · mEq KCl/L y velocidad máxima":
                    peripheral_high_conc_confirmed = st.checkbox(
                        "Confirmo que el protocolo del centro y el acceso permiten usar la concentración indicada por esta tabla",
                        key="iv_k_peripheral_high_conc_confirm",
                        help="La tabla adjunta puede indicar concentraciones superiores a 60 mEq/L. La app las muestra solo tras esta confirmación explícita; verifica también el límite total de aporte y la velocidad.",
                    )
            else:
                max_k_concentration = st.number_input(
                    "Máxima concentración final de K autorizada por protocolo (mEq/L; 0 si no está definida)",
                    min_value=0.0, value=0.0, step=10.0, key="iv_k_central_max_conc",
                    help="No hay un límite universal central fijado por esta app. Introduce el máximo del protocolo local; sin él no se muestra una preparación."
                )
        if k_schedule == "Tabla adjunta · mEq KCl/L y velocidad máxima":
            if table_kcl_add_mEq_L is None:
                pass  # ya se muestra el aviso de intervalo sin fila
            elif k_fluid_rate <= 0 or k_stock <= 0:
                st.info("Introduce el ritmo de infusión de la bolsa y la concentración del KCl para calcular la preparación de la tabla.")
            elif k_fluid_rate > table_vmax_mlkg_h * weight:
                st.error(f"El ritmo de la bolsa ({k_fluid_rate:.3g} mL/h) supera el máximo de la tabla para este peso ({table_vmax_mlkg_h * weight:.3g} mL/h). No se calcula una preparación a ese ritmo.")
            else:
                additive_ml = (table_kcl_add_mEq_L * k_bag_ml / 1000) / k_stock
                base_fluid_ml = k_bag_ml - additive_ml
                base_k_mEq_ml = k_base / 1000
                total_k_mEq = additive_ml * k_stock + base_fluid_ml * base_k_mEq_ml
                final_k_concentration = total_k_mEq / (k_bag_ml / 1000)
                actual_kcl_rate = table_kcl_add_mEq_L * k_fluid_rate / (1000 * weight)
                actual_total_k_rate = final_k_concentration * k_fluid_rate / (1000 * weight)
                allowed_by_absolute_max = 0.5 * weight * 1000 / final_k_concentration if final_k_concentration > 0 else 0.0
                actual_allowed_rate = min(table_vmax_mlkg_h * weight, allowed_by_absolute_max)
                if additive_ml >= k_bag_ml or base_fluid_ml < 0:
                    st.error("El volumen calculado de KCl supera el volumen final de la bolsa. No existe una preparación válida con esta concentración de stock.")
                elif k_access == "Vía central" and max_k_concentration <= 0:
                    st.warning("Indica el máximo de concentración permitido por el protocolo local para esta vía central antes de calcular la preparación.")
                elif k_access == "Vía periférica" and final_k_concentration > max_k_concentration and not peripheral_high_conc_confirmed:
                    st.warning(f"La preparación de la tabla resulta en {final_k_concentration:.3g} mEq/L totales (incluye el K del fluido base), por encima del umbral conservador de {max_k_concentration:.0f} mEq/L para vía periférica. Comprueba el protocolo y el acceso; marca la confirmación solo si está autorizado.")
                elif k_access == "Vía central" and final_k_concentration > max_k_concentration:
                    st.metric("KCl matemático requerido · NO PREPARAR", f"{additive_ml:.3g} mL", f"Concentración final: {final_k_concentration:.3g} mEq/L")
                    st.error(f"Supera el máximo seleccionado ({max_k_concentration:.3g} mEq/L) para {k_access.lower()}; no uses el volumen teórico como receta.")
                elif actual_total_k_rate > 0.5:
                    st.error(f"El aporte total calculado, incluyendo el K de la solución base, sería {actual_total_k_rate:.3f} mEq/kg/h y superaría 0,5 mEq/kg/h. Reduce el ritmo de la bolsa según valoración veterinaria.")
                else:
                    added_mEq = additive_ml * k_stock
                    st.subheader(f"Preparación según tabla para {k_bag_ml:g} mL finales")
                    prep_cols = st.columns(3)
                    # Cuatro cifras significativas evitan ocultar el 0,5 mL de
                    # solución base en mezclas como 242,5 mL + 7,5 mL = 250 mL.
                    prep_cols[0].metric(f"{k_base_solution} a medir", f"{base_fluid_ml:.4g} mL")
                    prep_cols[1].metric(f"KCl concentrado a añadir ({k_stock:g} mEq/mL)", f"{additive_ml:.4g} mL", f"{added_mEq:.3g} mEq de KCl")
                    prep_cols[2].metric("Volumen final", f"{k_bag_ml:g} mL")
                    st.write(f"**Preparación:** medir **{base_fluid_ml:.4g} mL de {k_base_solution}** y añadir **{additive_ml:.4g} mL de KCl**; mezclar completamente.")
                    st.write(f"KCl en la mezcla: **{table_kcl_add_mEq_L:.0f} mEq/L añadidos** · K total estimado incluyendo el fluido base: **{final_k_concentration:.3g} mEq/L**. A {k_fluid_rate:.3g} mL/h, el aporte calculado es **{actual_kcl_rate:.3f} mEq/kg/h de KCl** ({actual_total_k_rate:.3f} mEq/kg/h incluyendo el K base).")
                    st.metric("Máximo de la tabla para este peso", f"{table_vmax_mlkg_h * weight:.3g} mL/h", f"Máximo por tope de 0,5 mEq/kg/h y K base: {actual_allowed_rate:.3g} mL/h")
                    st.caption("La tabla da una concentración y una velocidad máxima, no una velocidad objetivo. Comprueba acceso IV, etiqueta, compatibilidad, diuresis, función renal y protocolo local. Nunca administrar en bolo; usar bomba y controlar electrolitos/ECG según gravedad.")
        elif k_rate > 0 and k_fluid_rate > 0 and k_stock > 0:
            required_mEq_h = k_rate * weight
            target_mEq_L = required_mEq_h / k_fluid_rate * 1000
            base_k_mEq_ml = k_base / 1000
            stock_net_mEq_ml = k_stock - base_k_mEq_ml
            if k_rate > 0.5:
                st.error("El aporte supera el máximo de 0,5 mEq/kg/h: no se calcula.")
            elif target_mEq_L < k_base:
                st.error(f"La solución base ({k_base:g} mEq/L de K) ya supera la concentración objetivo ({target_mEq_L:.3g} mEq/L). Con esta solución no se puede alcanzar ese aporte añadiendo KCl.")
            elif stock_net_mEq_ml <= 0:
                st.error("La concentración indicada del KCl no permite preparar esta mezcla; comprueba la etiqueta y las unidades.")
            elif k_access == "Vía central" and max_k_concentration <= 0:
                theoretical_kcl_ml = ((target_mEq_L - k_base) * k_bag_ml / 1000) / stock_net_mEq_ml
                st.metric("KCl matemático requerido · NO PREPARAR", f"{theoretical_kcl_ml:.3g} mL")
                st.warning(f"El cálculo matemático corresponde a {k_bag_ml:g} mL finales, pero no es una receta. Introduce el máximo de concentración que autoriza el protocolo local para esta vía central antes de obtener una preparación validada.")
            elif target_mEq_L > max_k_concentration:
                theoretical_kcl_ml = ((target_mEq_L - k_base) * k_bag_ml / 1000) / stock_net_mEq_ml
                st.metric("KCl matemático requerido · NO PREPARAR", f"{theoretical_kcl_ml:.3g} mL", f"La concentración calculada sería {target_mEq_L:.3g} mEq/L")
                st.error(f"Supera el máximo seleccionado ({max_k_concentration:.3g} mEq/L) para {k_access.lower()}; no existe una preparación válida con estos datos. Revisa pauta, ritmo total y protocolo IV. No uses el volumen teórico como receta.")
            else:
                required_total_mEq = target_mEq_L * k_bag_ml / 1000
                additive_ml = ((target_mEq_L - k_base) * k_bag_ml / 1000) / stock_net_mEq_ml
                base_fluid_ml = k_bag_ml - additive_ml
                if additive_ml >= k_bag_ml or base_fluid_ml < 0:
                    st.error(f"Con el ritmo automático de {k_rate:.3f} mEq/kg/h y una bomba a {k_fluid_rate:.3g} mL/h, la mezcla tendría que aportar {target_mEq_L:.3g} mEq/L. El cálculo requeriría {additive_ml:.3g} mL de KCl para un volumen final de {k_bag_ml:g} mL, por lo que no queda volumen para la solución base. No existe una preparación válida con estos valores.")
                    st.info("El campo de mL/h es el ritmo de infusión de toda la bolsa. Introduce el ritmo real prescrito para esa bolsa. No cambies el ritmo de K prescrito solo para obtener una mezcla que quepa.")
                else:
                    added_mEq = additive_ml * k_stock
                    base_mEq = base_fluid_ml * base_k_mEq_ml
                    total_mEq = added_mEq + base_mEq
                    st.subheader(f"Preparación para {k_bag_ml:g} mL finales")
                    prep_cols = st.columns(3)
                    prep_cols[0].metric(f"{k_base_solution} a medir", f"{base_fluid_ml:.4g} mL")
                    prep_cols[1].metric(f"KCl concentrado a añadir ({k_stock:g} mEq/mL)", f"{additive_ml:.4g} mL", f"{added_mEq:.3g} mEq de KCl")
                    prep_cols[2].metric("Volumen final", f"{k_bag_ml:g} mL")
                    st.write(f"**Preparación:** medir **{base_fluid_ml:.4g} mL de {k_base_solution}** y añadir **{additive_ml:.4g} mL de KCl**. Mezclar muy bien. No añadir el KCl a una bolsa que ya tenga el volumen final completo: retirar primero el volumen de KCl o preparar el volumen base calculado.")
                    st.write(f"Aporte a {k_fluid_rate:g} mL/h: **{required_mEq_h:.3g} mEq/h ({k_rate:.3f} mEq/kg/h)** · concentración final estimada: **{total_mEq / (k_bag_ml / 1000):.3g} mEq/L**.")
                    st.caption("Cálculo de composición basado en el K que ya contiene la solución base. Verifica la concentración real de la etiqueta, la vía, compatibilidad, diuresis, función renal y protocolo local. El volumen y ritmo deben validarse clínicamente; usar bomba, mezclar completamente y controlar K/ECG según gravedad.")
        elif k_rate > 0 and k_fluid_rate <= 0:
            st.error("No hay un ritmo disponible para la solución con KCl dentro del límite total de fluidos.")
        else:
            st.info("Introduce el ritmo de infusión de la bolsa completa y la concentración de KCl para obtener los mL de solución base y de KCl.")
        st.caption("El consenso IRIS de LRA (2024) recomienda suplementar la hipopotasemia persistente, preferir vía IV hasta normalizar y vigilar magnesio si es refractaria; no fija una pauta numérica única de KCl IV. [Consenso IRIS](https://doi.org/10.1016/j.tvjl.2024.106068).")
        st.markdown("Fuente de seguridad: [AAHA 2024 Fluid Therapy Guidelines, hipopotasemia](https://www.aaha.org/resources/2024-aaha-fluid-therapy-guidelines-for-dogs-and-cats/section-5-fluid-therapy-in-ill-patients/). Máximo recomendado de suplementación IV: 0,5 mEq/kg/h; nunca administrar fluidos con KCl en bolo.")

st.markdown('<div id="cri-calculo"></div>', unsafe_allow_html=True)
with st.expander("Cálculo de CRI", expanded=False):
    st.divider()
    st.header("Cálculo de CRI")
    st.caption(
        "Calcula por separado el volumen de varios fármacos para sus respectivas CRI, "
        "eligiendo el volumen final o el ritmo en mL/h. Introduce las dosis prescritas; "
        "al escribir un medicamento aparecerán referencias disponibles."
    )

    with st.container(border=True):
        st.markdown("**Fórmula**")
        st.latex(
            r"\text{Cantidad de fármaco (mL)} = "
            r"\frac{\text{Dosis equivalente por hora (unidad/kg/h)} \times \text{Peso (kg)} \times "
            r"\text{Duración (h)}}{\text{Concentración (misma unidad/mL)}}"
        )
        st.caption(
            "Puedes introducir dosis por hora, minuto o día (incluidas mg/kg/día y µg/kg/día). "
            "La aplicación convierte automáticamente la dosis diaria a una tasa horaria para calcular la CRI. "
            "En preparaciones separadas, cada medicamento se calcula por separado. Si seleccionas una misma jeringa/bolsa, "
            "se calcula un único volumen final y un ritmo común para la mezcla. Puedes indicar el volumen final o el ritmo "
            "deseado; con la duración se calcula el otro. Si indicas ambos, deben coincidir. "
            "El diluyente es el volumen final menos el volumen del medicamento. La dosis y la concentración deben "
            "pertenecer a la misma familia: masa con masa o UI/mUI con UI/mUI. La actividad "
            "no se convierte a masa porque la equivalencia depende del medicamento."
        )

    st.caption(f"Peso aplicado a todos los cálculos: **{weight:.2f} kg** (tomado de Datos del paciente).")
    if "cri_medications_v3" not in st.session_state:
        st.session_state.cri_medications_v3 = pd.DataFrame(
            [{
                "Medicamento": "",
                "Dosis prescrita": 0.0,
                "Unidad dosis": "mg/kg/h",
                "Duración (h)": 0.0,
                "Concentración": 0.0,
                "Unidad concentración": "mg/mL",
                "Ritmo objetivo (mL/h)": 0.0,
                "Volumen final deseado (mL)": 0.0,
            }]
        )

    # Migrate the previous editor column name when a session survives an app update.
    if "Dosis prescrita (mg/kg/h)" in st.session_state.cri_medications_v3.columns:
        st.session_state.cri_medications_v3 = st.session_state.cri_medications_v3.rename(
            columns={"Dosis prescrita (mg/kg/h)": "Dosis prescrita"}
        )

    cri_preparation_mode = st.radio(
        "¿Cómo se administrarán los medicamentos?",
        ["Preparaciones separadas", "Juntos en una misma jeringa/bolsa"],
        horizontal=True,
        key="cri_preparation_mode",
        help="En la mezcla conjunta se calcula un único volumen final y un único ritmo para toda la jeringa/bolsa.",
    )
    shared_cri_duration = 0.0
    shared_cri_final_volume = 0.0
    shared_cri_rate = 0.0
    if cri_preparation_mode == "Juntos en una misma jeringa/bolsa":
        st.info("Introduce cada fármaco una sola vez. La app sumará los volúmenes de fármaco, calculará el diluyente una sola vez y usará un único ritmo para toda la mezcla.")
        shared_volume_or_rate = st.radio(
            "¿Qué dato quieres fijar para la mezcla?",
            ["Ritmo total de la mezcla", "Volumen final total"],
            horizontal=True,
            key="cri_shared_mode",
            help="El ritmo es el de toda la jeringa/bolsa, no un ritmo por medicamento. La duración y el otro valor se relacionan mediante volumen = ritmo × duración.",
        )
        shared_cols = st.columns(3)
        shared_cri_duration = shared_cols[0].number_input("Duración común (h)", min_value=0.0, value=0.0, step=0.5, key="cri_shared_duration")
        if shared_volume_or_rate == "Volumen final total":
            shared_cri_final_volume = shared_cols[1].number_input("Volumen final total (mL)", min_value=0.0, value=0.0, step=1.0, key="cri_shared_volume")
            if shared_cri_duration > 0:
                shared_cri_rate = shared_cri_final_volume / shared_cri_duration
                if shared_cri_final_volume > 0:
                    shared_cols[2].metric("Ritmo total calculado", f"{shared_cri_rate:.3g} mL/h")
        else:
            shared_cri_rate = shared_cols[1].number_input("Ritmo total de la mezcla (mL/h)", min_value=0.0, value=0.0, step=0.1, key="cri_shared_rate")
            shared_cri_final_volume = shared_cri_rate * shared_cri_duration
            if shared_cri_rate > 0 and shared_cri_duration > 0:
                shared_cols[2].metric("Volumen final calculado", f"{shared_cri_final_volume:.3g} mL")

    cri_inputs = st.data_editor(
        st.session_state.cri_medications_v3,
        key="cri_medications_editor_v4",
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        column_config={
            "Medicamento": st.column_config.TextColumn(
                "Medicamento",
                width=120,
                help="Nombre para identificar el fármaco; no se sugieren medicamentos.",
            ),
            "Dosis prescrita": st.column_config.NumberColumn(
                "Dosis", width=80, min_value=0.0, step=0.01, format="%.6g",
                help="Introduce el valor indicado en la prescripción y selecciona su unidad, por ejemplo mg/kg/día o µg/kg/día.",
            ),
            "Unidad dosis": st.column_config.SelectboxColumn(
                "Unidad dosis", width=95,
                options=[
                    "µg/kg/día", "mg/kg/día", "g/kg/día",
                    "UI/kg/día", "mUI/kg/día",
                    "µg/kg/h", "µg/kg/min",
                    "mg/kg/h", "mg/kg/min",
                    "g/kg/h", "g/kg/min",
                    "UI/kg/h", "UI/kg/min",
                    "mUI/kg/h", "mUI/kg/min",
                ],
                default="mg/kg/h",
            ),
            "Duración (h)": st.column_config.NumberColumn(
                "Duración (h)", width=85, min_value=0.0, step=0.5, format="%.6g"
            ),
            "Concentración": st.column_config.NumberColumn(
                "Conc.", width=80, min_value=0.0, step=0.1, format="%.6g"
            ),
            "Unidad concentración": st.column_config.SelectboxColumn(
                "Unidad conc.", width=95,
                options=["µg/mL", "mg/mL", "g/mL", "UI/mL", "mUI/mL"],
                default="mg/mL",
            ),
            "Ritmo objetivo (mL/h)": st.column_config.NumberColumn(
                "Ritmo mL/h",
                width=90,
                min_value=0.0,
                step=0.1,
                format="%.6g",
                help="Opcional. Si lo indicas, se calcula el volumen final como ritmo × duración.",
            ),
            "Volumen final deseado (mL)": st.column_config.NumberColumn(
                "Vol. final mL",
                width=100,
                min_value=0.0,
                step=1.0,
                format="%.6g",
                help="Opcional si indicas ritmo. Si ambos están llenos, deben ser coherentes con la duración.",
            ),
        },
    )

    cri_results = []
    cri_errors = []
    total_cri_final_volume = shared_cri_final_volume
    for row_number, row in cri_inputs.iterrows():
        name = str(row.get("Medicamento", "")).strip()
        dose = row.get("Dosis prescrita")
        dose_unit = row.get("Unidad dosis", "mg/kg/h")
        duration = row.get("Duración (h)")
        concentration = row.get("Concentración")
        concentration_unit = row.get("Unidad concentración", "mg/mL")
        target_rate = row.get("Ritmo objetivo (mL/h)")
        final_volume = row.get("Volumen final deseado (mL)")

        # Ignora filas vacías que quedan disponibles para añadir otro medicamento.
        values = (dose, duration, concentration, target_rate, final_volume)
        if not name and all(pd.isna(value) or value == 0 for value in values):
            continue

        row_label = name or f"Fila {row_number + 1}"
        if not name:
            cri_errors.append(f"Fila {row_number + 1}: indica el nombre del medicamento.")
            continue
        if pd.isna(dose) or dose <= 0:
            cri_errors.append(f"{row_label}: la dosis debe ser mayor que 0 {dose_unit}.")
            continue
        if cri_preparation_mode == "Juntos en una misma jeringa/bolsa":
            duration = shared_cri_duration
        if pd.isna(duration) or duration <= 0:
            cri_errors.append(f"{row_label}: la duración debe ser mayor que 0 h.")
            continue
        if pd.isna(concentration) or concentration <= 0:
            cri_errors.append(f"{row_label}: la concentración debe ser mayor que 0.")
            continue
        if cri_preparation_mode == "Juntos en una misma jeringa/bolsa":
            has_target_rate = shared_cri_rate > 0
            has_final_volume = shared_cri_final_volume > 0
            target_rate = shared_cri_rate
            final_volume = shared_cri_final_volume
        else:
            has_target_rate = not pd.isna(target_rate) and target_rate > 0
            has_final_volume = not pd.isna(final_volume) and final_volume > 0
        if not has_target_rate and not has_final_volume:
            cri_errors.append(
                f"{row_label}: indica un volumen final mayor que 0 mL o un ritmo objetivo mayor que 0 mL/h."
            )
            continue

        dose_is_ui = dose_unit.startswith("UI/") or dose_unit.startswith("mUI/")
        concentration_is_ui = concentration_unit.startswith("UI/") or concentration_unit.startswith("mUI/")
        if dose_is_ui != concentration_is_ui:
            cri_errors.append(
                f"{row_label}: las unidades no coinciden. Una dosis en UI/mUI por kg y tiempo "
                "requiere concentración en UI/mUI por mL; las dosis de masa requieren concentración de masa."
            )
            continue

        dose_to_base_per_hour = {
            "µg/kg/día": ("mass", 0.001, 1.0 / 24.0),
            "mg/kg/día": ("mass", 1.0, 1.0 / 24.0),
            "g/kg/día": ("mass", 1000.0, 1.0 / 24.0),
            "UI/kg/día": ("activity", 1.0, 1.0 / 24.0),
            "mUI/kg/día": ("activity", 0.001, 1.0 / 24.0),
            "µg/kg/h": ("mass", 0.001, 1.0),
            "µg/kg/min": ("mass", 0.001, 60.0),
            "mg/kg/h": ("mass", 1.0, 1.0),
            "mg/kg/min": ("mass", 1.0, 60.0),
            "g/kg/h": ("mass", 1000.0, 1.0),
            "g/kg/min": ("mass", 1000.0, 60.0),
            "UI/kg/h": ("activity", 1.0, 1.0),
            "UI/kg/min": ("activity", 1.0, 60.0),
            "mUI/kg/h": ("activity", 0.001, 1.0),
            "mUI/kg/min": ("activity", 0.001, 60.0),
        }
        concentration_to_base = {
            "µg/mL": ("mass", 0.001),
            "mg/mL": ("mass", 1.0),
            "g/mL": ("mass", 1000.0),
            "UI/mL": ("activity", 1.0),
            "mUI/mL": ("activity", 0.001),
        }
        dose_family, dose_unit_factor, dose_time_factor = dose_to_base_per_hour[dose_unit]
        concentration_family, concentration_factor = concentration_to_base[concentration_unit]
        if dose_family != concentration_family:
            cri_errors.append(
                f"{row_label}: la dosis y la concentración deben pertenecer a la misma familia "
                "(masa con masa o UI/mUI con UI/mUI). No se convierten unidades de actividad a masa."
            )
            continue

        dose_base = float(dose) * dose_unit_factor * dose_time_factor
        concentration_base = float(concentration) * concentration_factor

        medication_volume_ml = (dose_base * weight * float(duration)) / concentration_base
        if has_target_rate:
            calculated_final_volume = float(target_rate) * float(duration)
            if has_final_volume and abs(float(final_volume) - calculated_final_volume) > 0.01:
                cri_errors.append(
                    f"{row_label}: el ritmo {format_cri_value(float(target_rate))} mL/h durante "
                    f"{format_cri_value(float(duration))} h corresponde a "
                    f"{format_cri_value(calculated_final_volume)} mL, no a "
                    f"{format_cri_value(float(final_volume))} mL. Ajusta uno de los dos valores."
                )
                continue
            calculated_rate = float(target_rate)
        else:
            calculated_final_volume = float(final_volume)
            calculated_rate = calculated_final_volume / float(duration)

        if cri_preparation_mode == "Juntos en una misma jeringa/bolsa":
            diluent_volume_ml = 0.0  # el diluyente se calcula una única vez con la suma de todos los fármacos
        elif calculated_final_volume < medication_volume_ml:
            minimum_rate = (dose_base * weight) / concentration_base
            if has_target_rate:
                cri_errors.append(
                    f"{row_label}: con la dosis y concentración introducidas, se necesitan "
                    f"{format_cri_value(medication_volume_ml)} mL de fármaco para {format_cri_value(float(duration))} h. "
                    f"Eso requiere al menos {format_cri_value(minimum_rate)} mL/h, pero indicaste "
                    f"{format_cri_value(float(target_rate))} mL/h ({format_cri_value(calculated_final_volume)} mL finales). "
                    "La combinación no es posible con estos datos. Verifica la prescripción, la concentración "
                    "y el objetivo de volumen/ritmo; este cálculo no recomienda ajustar la dosis."
                )
            else:
                cri_errors.append(
                    f"{row_label}: el volumen final indicado ({format_cri_value(calculated_final_volume)} mL) "
                    f"es menor que los {format_cri_value(medication_volume_ml)} mL de fármaco requeridos "
                    f"por la dosis prescrita para {format_cri_value(float(duration))} h. "
                    f"Se necesita un volumen final de al menos {format_cri_value(medication_volume_ml)} mL "
                    f"(ritmo mínimo {format_cri_value(minimum_rate)} mL/h). Verifica los datos; "
                    "este cálculo no recomienda ajustar la dosis."
                )
            continue
        else:
            diluent_volume_ml = calculated_final_volume - medication_volume_ml
        cri_results.append(
            {
                "Medicamento": name,
                "Dosis prescrita": f"{format_cri_value(float(dose))} {dose_unit}",
                "Concentración": f"{format_cri_value(float(concentration))} {concentration_unit}",
                "Medicamento a extraer (mL)": medication_volume_ml,
                "Diluyente a añadir (mL)": diluent_volume_ml,
                "Volumen final (mL)": calculated_final_volume,
                "Ritmo de infusión (mL/h)": calculated_rate,
            }
        )

    for error in cri_errors:
        st.error(error)

    cri_reference_queries = []
    for row_number, row in cri_inputs.iterrows():
        medication_name = str(row.get("Medicamento", "")).strip()
        if medication_name:
            cri_reference_queries.append((row_number, medication_name))

    if cri_reference_queries:
        st.subheader("Bibliografía de CRI por medicamento")
        st.caption(
            "Catálogo inicial para perros y gatos; no es exhaustivo ni se actualiza automáticamente. "
            "Cuando existe una guía o consenso aplicable a esa indicación, se muestra primero; "
            "los manuales clínicos quedan como referencias complementarias. Cada fuente muestra su fecha."
        )
        for row_number, medication_name in cri_reference_queries:
            normalized_name = normalize_drug_name(medication_name)
            matching_references = [
                reference
                for reference in CRI_DOSE_REFERENCES
                if any(
                    normalize_drug_name(alias) == normalized_name
                    or (
                        len(normalize_drug_name(alias)) >= 8
                        and normalize_drug_name(alias) in normalized_name
                    )
                    for alias in reference["aliases"]
                )
                and normalize_drug_name(species)
                in [normalize_drug_name(item.strip()) for item in reference["species"].split("/")]
            ]
            def reference_priority(reference: dict) -> int:
                source_type = CRI_REFERENCE_SOURCES[reference["source"]]["type"]
                if source_type.startswith(("Guía", "Consenso")):
                    return 0
                if source_type.startswith("Ficha técnica"):
                    return 1
                if "revisada por pares" in source_type:
                    return 2
                return 3

            matching_references.sort(key=reference_priority)

            with st.expander(f"{medication_name} · {species}", expanded=bool(matching_references)):
                if not matching_references:
                    st.info(
                        "No hay una dosis de CRI con referencia en el catálogo actual para este "
                        "nombre y especie. Usa la dosis prescrita y consulta una fuente veterinaria actual."
                    )
                    continue

                for reference in matching_references:
                    source = CRI_REFERENCE_SOURCES[reference["source"]]
                    st.markdown(f"**Especie:** {reference['species']}")
                    st.markdown(f"**Régimen de referencia publicado:** {reference['regimen']}")
                    st.write(reference["context"])
                    st.markdown(
                        f"**Fuente ({source['type']}):** [{source['title']}]({source['url']}) · {source['updated']}"
                    )
                st.caption(
                    "La referencia no se copia a la dosis del cálculo: verifica indicación, "
                    "paciente, formulación y protocolo local antes de prescribir."
                )

    if cri_results:
        st.subheader("Resultados por medicamento")
        cri_display = pd.DataFrame(cri_results)
        if cri_preparation_mode == "Juntos en una misma jeringa/bolsa":
            cri_display["Diluyente a añadir (mL)"] = "Incluido en el diluyente común inferior"
            cri_display["Volumen final (mL)"] = f"Común: {format_cri_value(total_cri_final_volume)}"
            cri_display["Ritmo de infusión (mL/h)"] = f"Común: {format_cri_value(shared_cri_rate)}"
            st.dataframe(cri_display, width="stretch", hide_index=True)
        else:
            st.dataframe(
                cri_display.style.format(
                    {
                        "Medicamento a extraer (mL)": format_cri_value,
                        "Diluyente a añadir (mL)": format_cri_value,
                        "Volumen final (mL)": format_cri_value,
                        "Ritmo de infusión (mL/h)": format_cri_value,
                    }
                ),
                width="stretch",
                hide_index=True,
            )
        if cri_preparation_mode == "Juntos en una misma jeringa/bolsa":
            total_cri_drug = sum(item["Medicamento a extraer (mL)"] for item in cri_results)
            if not cri_errors and total_cri_final_volume < total_cri_drug:
                st.error(f"El volumen final común ({format_cri_value(total_cri_final_volume)} mL) no alcanza para los {format_cri_value(total_cri_drug)} mL de fármacos. Aumenta el volumen final o revisa las entradas prescritas.")
            elif not cri_errors:
                total_cri_diluent = total_cri_final_volume - total_cri_drug
                st.markdown("### Preparación conjunta")
                cri_totals = st.columns(4)
                cri_totals[0].metric("Fármacos a cargar", f"{format_cri_value(total_cri_drug)} mL")
                cri_totals[1].metric("Diluyente a añadir una vez", f"{format_cri_value(total_cri_diluent)} mL")
                cri_totals[2].metric("Volumen final de la jeringa", f"{format_cri_value(total_cri_final_volume)} mL")
                cri_totals[3].metric("Ritmo común", f"{format_cri_value(shared_cri_rate)} mL/h")
                st.write(f"Duración común: **{format_cri_value(shared_cri_duration)} h**. El diluyente se añade una sola vez a la mezcla; no se suman volúmenes finales por fármaco.")
                st.warning("Verifica compatibilidad, estabilidad, concentración final y protocolo antes de mezclar. El cálculo solo resuelve volúmenes; no valida que los fármacos puedan compartir jeringa/bolsa.")
        else:
            st.info("Modo de preparaciones separadas: cada fila corresponde a su propia jeringa/bolsa y conserva su propio volumen final y ritmo. No se suman entre sí.")
    elif not cri_errors:
        st.info("Añade una fila e introduce medicamento, dosis, duración y concentración; después elige volumen final o ritmo en mL/h.")

    st.caption(
        "El ritmo mostrado corresponde solo a esa preparación de CRI; ten en cuenta los demás fluidos "
        "administrados al valorar el aporte total. El diluyente se calcula como volumen final menos "
        "volumen del medicamento. La app no calcula el aporte combinado de otros fluidos ni confirma "
        "compatibilidad o estabilidad. Verifica siempre "
        "las unidades y la preparación prescrita. Los valores se redondean solo para mostrarse. "
        "La bibliografía disponible es una selección inicial, no una lista de todos los fármacos CRI."
    )


st.markdown('<div id="curva-glucosa"></div>', unsafe_allow_html=True)
with st.expander("Curva de glucosa", expanded=False):
    st.divider()
    st.header("Curva de glucosa")
    st.caption(
        "Introduce las mediciones a lo largo del intervalo entre dosis. La gráfica y el resumen se actualizan "
        "con los datos introducidos. La orientación de dosis es una referencia para revisar con el veterinario, "
        "no una prescripción automática."
    )

    if species == "Canino":
        insulin_options = [
            "Insulina porcina lente (U-40)", "NPH (U-100)", "PZI / protamina zinc (U-40)",
            "Glargina U-100", "Glargina U-300", "Degludec", "Detemir", "Otra / no consta",
        ]
    else:
        insulin_options = [
            "Glargina U-100", "PZI / protamina zinc (U-40)", "Insulina porcina lente (U-40)",
            "Glargina U-300", "Degludec", "NPH (U-100)", "Otra / no consta", "No usa insulina (SGLT2)",
        ]

    insulin_cols = st.columns(3)
    insulin_type = insulin_cols[0].selectbox("Tipo de insulina", insulin_options, key="curve_insulin_type")
    current_dose = insulin_cols[1].number_input(
        "Dosis prescrita actual (U por administración)", min_value=0.0, value=0.0,
        step=0.5, format="%.2f", help="Opcional: anota la dosis que ya prescribió el veterinario.",
        key="curve_insulin_dose",
    )
    dosing_interval = insulin_cols[2].selectbox(
        "Intervalo prescrito", ["Cada 12 h", "Cada 24 h", "Otro / no consta"],
        key="curve_insulin_interval",
    )
    st.caption(
        "Anota la dosis en unidades (U), no en mL. Comprueba que la concentración de la insulina "
        "(p. ej., U-40 o U-100) coincide con la jeringa o dispositivo utilizado."
    )
    if species == "Canino" and insulin_type in {"Insulina porcina lente (U-40)", "NPH (U-100)"}:
        st.caption(
            "Referencia AAHA 2026 de inicio para estas insulinas: 0,25–0,5 U/kg cada 12 h. "
            "La guía recomienda calcular con el peso ideal estimado y redondear hacia abajo a unidades enteras; "
            "esto no es una recomendación para cambiar la dosis actual."
        )
    elif species == "Felino" and insulin_type in {"Glargina U-100", "PZI / protamina zinc (U-40)"}:
        st.caption(
            "Referencia AAHA 2026 de inicio: habitualmente 1 U por gato cada 12 h para glargina U-100 o PZI. "
            "Es una dosis inicial de referencia, no una recomendación para cambiar el tratamiento actual."
        )
    elif species == "Felino" and insulin_type == "Glargina U-300":
        st.caption(
            "Referencia AAHA 2026 de inicio para glargina U-300: 0,5 U/kg cada 12–24 h o 2 U por gato cada 24 h, "
            "según el protocolo y el paciente. No se debe extrapolar a otras insulinas ni usar para ajustar esta curva."
        )

    curve_context = st.radio(
        "Dónde se realizó la curva",
        ["En casa", "En clínica"],
        horizontal=True,
        key="glucose_curve_context",
    )
    clinical_signs = st.multiselect(
        "Signos observados durante este periodo (opcional)",
        ["Poliuria", "Polidipsia", "Polifagia", "Pérdida de peso", "Signos compatibles con hipoglucemia"],
        key="glucose_curve_signs",
    )
    hyperglycemia_signs = {"Poliuria", "Polidipsia", "Polifagia", "Pérdida de peso"}.intersection(clinical_signs)

    if "glucose_curve_data_v1" not in st.session_state:
        st.session_state.glucose_curve_data_v1 = pd.DataFrame(
            {
                "Tiempo desde comida/insulina (h)": [0, 2, 4, 6, 8, 10, 12],
                "Glucemia (mg/dL)": [None] * 7,
            }
        )

    curve_inputs = st.data_editor(
        st.session_state.glucose_curve_data_v1,
        key="glucose_curve_editor_v1",
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        column_config={
            "Tiempo desde comida/insulina (h)": st.column_config.NumberColumn(
                "Tiempo (h)", min_value=0.0, max_value=24.0, step=0.5, format="%.1f",
                help="Registra la medición basal en hora 0, justo antes de la comida y la dosis; luego anota el tiempo transcurrido.",
            ),
            "Glucemia (mg/dL)": st.column_config.NumberColumn(
                "Glucemia (mg/dL)", min_value=0.0, max_value=2000.0, step=1.0, format="%.0f",
            ),
        },
    )

    valid_curve = curve_inputs.dropna(
        subset=["Tiempo desde comida/insulina (h)", "Glucemia (mg/dL)"]
    ).copy()
    if not valid_curve.empty:
        valid_curve = valid_curve.sort_values("Tiempo desde comida/insulina (h)")
        duplicate_times = valid_curve["Tiempo desde comida/insulina (h)"].duplicated().any()
        if duplicate_times:
            st.warning("Hay horas repetidas. Asigna una hora distinta a cada medición para interpretar la curva.")
        else:
            st.subheader("Gráfica de glucosa")
            chart_data = valid_curve.copy()
            chart_data["Hora de toma"] = chart_data["Tiempo desde comida/insulina (h)"].map(lambda h: f"{h:g} h")
            hour_ticks = sorted(chart_data["Tiempo desde comida/insulina (h)"].astype(float).unique().tolist())
            x_field = "Tiempo desde comida/insulina (h)"
            y_field = "Glucemia (mg/dL)"
            chart_base = alt.Chart(chart_data)
            glucose_line = chart_base.mark_line(color="#1677d2", strokeWidth=3).encode(
                x=alt.X(
                    f"{x_field}:Q", title="Horas desde comida/insulina",
                    scale=alt.Scale(domain=[0, max(12.0, float(max(hour_ticks)))], nice=False),
                    axis=alt.Axis(values=hour_ticks, labelExpr="datum.value + ' h'", labelAngle=0),
                ),
                y=alt.Y(f"{y_field}:Q", title="Glucemia (mg/dL)", scale=alt.Scale(zero=False)),
                tooltip=[alt.Tooltip("Hora de toma:N"), alt.Tooltip(f"{y_field}:Q", format=".0f")],
            )
            glucose_points = chart_base.mark_circle(size=130, color="#0759a8", stroke="white", strokeWidth=1.5).encode(
                x=alt.X(f"{x_field}:Q"), y=alt.Y(f"{y_field}:Q"),
                tooltip=[alt.Tooltip("Hora de toma:N"), alt.Tooltip(f"{y_field}:Q", format=".0f")],
            )
            glucose_labels = chart_base.mark_text(dy=-15, fontSize=12, fontWeight="bold", color="#17324d").encode(
                x=alt.X(f"{x_field}:Q"), y=alt.Y(f"{y_field}:Q"),
                text=alt.Text(f"{y_field}:Q", format=".0f"),
            )
            st.altair_chart(
                alt.layer(glucose_line, glucose_points, glucose_labels)
                .properties(height=380)
                .interactive(),
                use_container_width=True,
            )
            st.caption("Cada punto marca una toma real; el eje X muestra las horas anotadas y la cifra sobre cada punto es la glucemia.")

            nadir_row = valid_curve.loc[valid_curve["Glucemia (mg/dL)"].idxmin()]
            nadir = float(nadir_row["Glucemia (mg/dL)"])
            nadir_time = float(nadir_row["Tiempo desde comida/insulina (h)"])
            duration_h = float(valid_curve["Tiempo desde comida/insulina (h)"].max())
            metrics = st.columns(4)
            metrics[0].metric(
                "Mínimo basal" if nadir_time == 0 else "Nadir observado",
                f"{nadir:.0f} mg/dL",
            )
            metrics[1].metric("Hora del nadir", f"{nadir_time:g} h")
            metrics[2].metric("Duración registrada", f"{duration_h:g} h")
            metrics[3].metric(
                "Rango medido",
                f"{valid_curve['Glucemia (mg/dL)'].min():.0f}–{valid_curve['Glucemia (mg/dL)'].max():.0f} mg/dL",
                f"{len(valid_curve)} mediciones",
            )
            with st.expander("Ver mediciones de la curva", expanded=False):
                st.dataframe(
                    valid_curve.rename(
                        columns={
                            "Tiempo desde comida/insulina (h)": "Tiempo (h)",
                            "Glucemia (mg/dL)": "Glucemia (mg/dL)",
                        }
                    ).style.format({"Tiempo (h)": "{:.1f}", "Glucemia (mg/dL)": "{:.0f}"}),
                    width="stretch",
                    hide_index=True,
                )

            st.subheader("Orientación según AAHA 2026")
            st.write(
                f"**Insulina registrada:** {insulin_type} · **Dosis anotada:** "
                f"{current_dose:g} U por administración · **Intervalo:** {dosing_interval}."
            )
            if nadir_time == 0:
                st.warning(
                    "La medición más baja es la basal de hora 0, antes de la comida y la insulina. "
                    "Todavía no identifica el nadir posterior a la dosis; interpreta las mediciones siguientes con el veterinario."
                )
            if species == "Felino" and curve_context == "En clínica":
                st.warning(
                    "AAHA 2026 no recomienda curvas realizadas en clínica para el seguimiento rutinario de gatos: "
                    "el estrés puede elevar la glucosa. Valora con el veterinario una curva en casa o monitorización continua (CGM)."
                )
            if species == "Felino":
                st.markdown(
                    "Para gatos tratados con insulina, AAHA describe habitualmente mediciones cada 2 horas "
                    "durante hasta 10–12 horas. Como referencia para insulinas no basales, el nadir ideal "
                    "es 80–150 mg/dL; se interpreta junto con los signos, el peso y el resto del intervalo. "
                    "Si recibe un inhibidor SGLT2, esta curva no debe usarse como seguimiento rutinario sin "
                    "indicación veterinaria específica."
                )
                low_threshold = 80
                glucose_target_description = "80–300 mg/dL durante la mayor parte del intervalo"
            else:
                st.markdown(
                    "Para perros tratados con insulina, AAHA describe mediciones antes de la dosis y luego "
                    "cada 2 horas durante hasta 10–12 horas. El nadir ideal es 80–150 mg/dL; también se "
                    "valoran el tiempo por debajo de 200 mg/dL, la duración del efecto, los signos y el peso."
                )
                low_threshold = 60
                glucose_target_description = "80–300 mg/dL durante la curva y <200 mg/dL durante la mayor parte del intervalo"

            if nadir < 60:
                st.error(
                    "Se registró una glucemia menor de 60 mg/dL. Contacta con el veterinario con urgencia; "
                    "si hay debilidad, temblores, desorientación, convulsiones o pérdida de conciencia, es una urgencia inmediata."
                )
            elif nadir < low_threshold:
                st.warning(
                    f"El nadir ({nadir:.0f} mg/dL) queda por debajo del intervalo de referencia señalado para esta especie. "
                    "Consulta al veterinario para revisar la curva y la seguridad del tratamiento."
                )
            elif nadir <= 150:
                st.success(
                    f"El nadir observado está dentro del intervalo de referencia 80–150 mg/dL. "
                    f"Valora cuánto tiempo permanece en {glucose_target_description} y si persisten signos clínicos."
                )
            else:
                st.info(
                    "El nadir supera 150 mg/dL. Una curva aislada no basta para decidir un cambio: "
                    "revisa signos, tendencia del peso, técnica y rutina de administración con el veterinario."
                )

            st.markdown("**Qué revisar sobre la dosis**")
            if species == "Canino":
                if nadir < 60:
                    st.warning(
                        "AAHA 2026: un nadir <60 mg/dL o hipoglucemia confirmada requiere revisión. "
                        "La guía contempla discutir una reducción aproximada del 10–25% si la hipoglucemia "
                        "prolongada está confirmada sin signos; con signos, la actuación y reducción deben "
                        "individualizarse con atención veterinaria. Confirma las lecturas bajas de CGM con "
                        "glucómetro veterinario cuando no haya signos."
                    )
                elif nadir > 150 and hyperglycemia_signs:
                    if current_dose > 0:
                        small_medium_candidates = f"{current_dose + 0.5:g}–{current_dose + 1.0:g} U"
                        medium_large_candidates = f"{current_dose + 1.0:g}–{current_dose + 2.0:g} U"
                        st.info(
                            f"Con nadir >150 mg/dL y signos clínicos, AAHA 2026 describe valorar con el veterinario "
                            f"un incremento habitual según tamaño: 0,5–1 U en perros pequeños/medianos "
                            f"(dosis resultante orientativa: {small_medium_candidates}) o 1–2 U en medianos/grandes "
                            f"(dosis resultante orientativa: {medium_large_candidates}). Parte de las {current_dose:g} U "
                            "anotadas; elige el contexto con el veterinario, no se aplica automáticamente. "
                            "Repetir curva/CGM en 5–14 días."
                        )
                    else:
                        st.info(
                            "Con nadir >150 mg/dL y signos, AAHA 2026 contempla valorar un aumento; en perros "
                            "describe incrementos habituales de 0,5–1 U en pequeños/medianos y 1–2 U en grandes. "
                            "No puede contextualizarse sin conocer la dosis y el tamaño del paciente; reevaluar en 5–14 días."
                        )
                elif nadir > 150:
                    st.info(
                        "Si no hay signos y el peso está estable, AAHA 2026 recomienda mantener la pauta y "
                        "reevaluar en 1–3 meses; si hay pérdida de peso no intencionada, ampliar la evaluación "
                        "y considerar ajuste supervisado."
                    )
                else:
                    st.info(
                        "Con nadir de 60–150 mg/dL, si los signos están controlados no suele requerirse ajuste. "
                        "Si persisten, valorar duración de acción, horario/frecuencia, CGM u otras enfermedades "
                        "antes de aumentar la dosis."
                    )
            else:
                if insulin_type == "No usa insulina (SGLT2)":
                    st.info(
                        "Esta interpretación de nadir y ajuste de dosis corresponde a insulina; no se debe aplicar "
                        "a un gato tratado con SGLT2. Sigue el protocolo de monitorización específico del fármaco."
                    )
                elif nadir < 60:
                    st.warning(
                        "AAHA 2026 recomienda considerar reducir la insulina ante hipoglucemia prolongada (<60 mg/dL) "
                        "o signos compatibles. En gatos, confirma y revisa de inmediato con el veterinario; no calcules "
                        "un cambio basándote solo en esta curva."
                    )
                elif nadir > 150:
                    st.info(
                        "Si el nadir no es aceptable, AAHA 2026 plantea considerar un aumento solo con evaluación "
                        "completa. En gatos no se recomienda convertir esta curva en una cantidad automática de U: "
                        "considera estrés, signos, peso, tipo de insulina y CGM; las curvas en clínica no se recomiendan "
                        "para el seguimiento rutinario."
                    )
                else:
                    st.info(
                        "El nadir está en el intervalo objetivo publicado. Si los signos y el peso son adecuados, "
                        "no cambies la dosis por esta curva aislada; monitoriza al gato y revisa la evolución con su veterinario."
                    )

            if clinical_signs:
                st.info(
                    "Hay signos clínicos seleccionados. AAHA recomienda interpretarlos junto con la curva; "
                    "la glucemia puntual o la curva por sí solas no determinan el control ni justifican ajustar la dosis."
                )
            if duration_h < 10:
                st.caption(
                    "La curva cubre menos de 10 horas; puede no mostrar todo el intervalo de acción de la insulina. "
                    "La guía describe habitualmente curvas de hasta 10–12 horas para insulinas no basales."
                )
            if insulin_type in {"Glargina U-300", "Degludec"}:
                st.caption(
                    "La insulina seleccionada es basal/de acción prolongada. Una curva puntual de 10–12 h puede "
                    "no describir el perfil completo; AAHA destaca valorar monitorización continua (CGM) y "
                    "considerar el perfil específico de esta formulación."
                )

            st.caption(
                "La respuesta puede variar entre días. Mantén, si es posible, la rutina habitual de comida, "
                "insulina, premios y actividad. No ajustes ni suspendas la insulina basándote únicamente en esta gráfica."
            )
    else:
        st.info("Introduce al menos una hora y una medición de glucosa para generar la gráfica.")

    with st.expander("Fuentes AAHA 2026", expanded=False):
        if species == "Felino":
            st.markdown(
            "- [AAHA 2026, Glucose Monitoring — Cats](https://www.aaha.org/resources/2026-aaha-diabetes-management-guidelines-for-cats/section-13-glucose-monitoring/)\n"
                "- [AAHA 2026, Insulin Treatment and Monitoring — Cats](https://www.aaha.org/resources/2026-aaha-diabetes-management-guidelines-for-cats/section-7-insulin-treatment-and-monitoring/)"
            )
        else:
            st.markdown(
                "- [AAHA 2026, Glucose Monitoring — Dogs](https://www.aaha.org/resources/2026-aaha-diabetes-management-guidelines-for-dogs/section-9-glucose-monitoring/)\n"
                "- [AAHA 2026, Monitoring Dogs Receiving Insulin](https://www.aaha.org/resources/2026-aaha-diabetes-management-guidelines-for-dogs/section-5-monitoring-dogs-receiving-insulin/)"
            )
        st.caption(
            "Los objetivos y ajustes dependen de especie, tipo de insulina y contexto del paciente. La dosis "
            "registrada sirve para contextualizar; la app no prescribe ni cambia una pauta."
        )

st.markdown('<div id="apoyo-renal"></div>', unsafe_allow_html=True)
with st.expander("Apoyo renal veterinario", expanded=False):
    # Módulo integrado de apoyo renal
    st.title("🩺 Apoyo renal veterinario — perros y gatos")
    st.caption("Clasificación, problemas tratables, opciones terapéuticas, cálculos de referencia y seguimiento.")
    st.warning(
        "Herramienta de apoyo para uso veterinario. No diagnostica ni prescribe automáticamente. "
        "Las dosis son referencias publicadas, no órdenes terapéuticas: confirmar paciente, producto, ficha técnica local, "
        "función renal, comorbilidades, interacciones y monitorización antes de usarlas."
    )

    with st.container(border=True):
        st.subheader("Contexto necesario para interpretar y orientar el tratamiento")
        st.caption(f"Paciente compartido con fluidoterapia: {species} · {weight:.2f} kg. Estas confirmaciones son visibles aquí porque determinan qué recomendaciones y cálculos se habilitan.")
        ctx1, ctx2, ctx3 = st.columns(3)
        with ctx1:
            mode = st.radio("Contexto", ["ERC estable", "LRA / cambio agudo", "Agudización de ERC"], key="renal_context")
        with ctx2:
            ckd_confirmed = st.checkbox("ERC confirmada", value=False, help="Confirma ERC antes de aplicar recomendaciones específicas de enfermedad crónica.")
            stable_hydrated = st.checkbox(
                "Paciente estable y adecuadamente hidratado", value=False,
                disabled=dehydration_present,
                help="Se desactiva mientras el panel de fluidoterapia indique deshidratación/hipovolemia.",
            ) and not dehydration_present
        with ctx3:
            excluded_prepost = st.checkbox("Causas prerrenales y posrenales investigadas", value=False)
            prior_stage = st.selectbox("Estadio ERC previo (si agudización)", ["No conocido", "IRIS 1", "IRIS 2", "IRIS 3", "IRIS 4"])
        st.caption("La estadificación de ERC requiere diagnóstico previo y mediciones estables, idealmente seriadas. Si no confirmas estos puntos, la app limitará las recomendaciones farmacológicas de ERC.")

    st.subheader("Datos clínicos y de laboratorio")
    st.caption("Completa los resultados disponibles y marca las casillas clínicas que correspondan. La creatinina actual es necesaria para clasificar ERC o LRA.")
    tab_renal, tab_urine_bp, tab_electrolytes, tab_blood, tab_clinical = st.tabs([
        "1 · Función renal", "2 · Orina, diuresis y presión", "3 · Electrolitos", "4 · Hematología y proteínas", "5 · Estado clínico y nutrición"
    ])
    with tab_renal:
        st.markdown("#### Creatinina y filtración renal")
        c1, c2 = st.columns(2)
        with c1:
            current_creat = st.number_input("Creatinina actual (mg/dL)", min_value=0.0, value=1.0, step=0.1, format="%.2f", help="Introduce el resultado más reciente. La clasificación IRIS usa creatinina en un paciente estable para ERC y la tendencia para LRA.")
            baseline_creat = st.number_input("Creatinina basal (mg/dL; si se conoce)", min_value=0.0, value=0.0, step=0.1, format="%.2f", help="Usa el valor previo estable. Déjalo en 0 si no hay basal conocida.")
            acute_48h = st.checkbox("Aumento ≥0,3 mg/dL en las últimas 48 horas")
        with c2:
            sdma = st.number_input("SDMA (µg/dL; 0 si no se midió)", min_value=0.0, value=0.0, step=1.0)
            usg = st.number_input("Densidad urinaria (USG; 0 si no se midió)", min_value=0.0, value=0.0, step=0.001, format="%.3f")
            st.info("Interpreta creatinina y SDMA junto con hidratación, masa muscular y mediciones anteriores.")
    with tab_urine_bp:
        c1, c2 = st.columns(2)
        with c1:
            upc = st.number_input("Cociente proteína/creatinina urinario (UPC)", min_value=0.0, value=0.0, step=0.05, format="%.2f")
            upc_persistent = st.checkbox("Proteinuria persistente; sedimento y cultivo revisados", help="Para interpretar la proteinuria renal, confirmar persistencia y descartar sedimento activo/infección.")
            oliguria = st.checkbox("Oliguria/anuria o diuresis <1 mL/kg/h durante ≥6 h", key="renal_oliguria")
            urine_output = st.number_input("Diuresis medida (mL/kg/h; 0 si no disponible)", min_value=0.0, value=0.0, step=0.1)
        with c2:
            sbp = st.number_input("Presión arterial sistólica (mmHg; 0 si no medida)", min_value=0, value=0, step=1)
            bp_confirmed = st.checkbox("Presión confirmada con lecturas seriadas", help="Usa mediciones estandarizadas; ACVIM recomienda descartar la primera y obtener 3–7 lecturas consecutivas.")
            tod = st.checkbox("Daño de órgano diana posiblemente asociado a hipertensión")
    with tab_electrolytes:
        c1, c2 = st.columns(2)
        with c1:
            phosphorus = st.number_input("Fósforo (mg/dL; 0 si no medido)", min_value=0.0, value=0.0, step=0.1)
            potassium = st.number_input("Potasio (mmol/L; 0 si no medido)", min_value=0.0, value=0.0, step=0.1)
            low_k_confirmed = st.checkbox("Potasio bajo según el intervalo del laboratorio")
        with c2:
            high_k_confirmed = st.checkbox("Potasio alto según el intervalo del laboratorio", key="renal_high_potassium")
            bicarbonate = st.number_input("Bicarbonato / CO₂ total (mmol/L; 0 si no medido)", min_value=0.0, value=0.0, step=0.5)
    with tab_blood:
        c1, c2 = st.columns(2)
        with c1:
            hct = st.number_input("Hematocrito (%) (0 si no medido)", min_value=0.0, value=0.0, step=1.0)
            anemia_persistent = st.checkbox("Anemia persistente en controles")
            anemia_symptomatic = st.checkbox("Signos compatibles con anemia importante (debilidad, colapso o disnea)")
        with c2:
            albumin = st.number_input("Albúmina (g/dL; 0 si no medida)", min_value=0.0, value=0.0, step=0.1)
            hypoalbuminemia_confirmed = st.checkbox("Albúmina baja según el intervalo del laboratorio")
    with tab_clinical:
        c1, c2 = st.columns(2)
        with c1:
            st.info(f"Deshidratación/hipovolemia marcada en fluidoterapia: **{'sí' if dehydration_present else 'no'}**. El porcentaje y el déficit se ajustan en el panel compartido.")
            hypotension = st.checkbox("Hipotensión o perfusión inadecuada", key="renal_hypotension")
            volume_overload = st.checkbox("Posible sobrecarga de volumen", key="renal_volume_overload")
        with c2:
            appetite = st.checkbox("Hiporexia/anorexia")
            nausea = st.checkbox("Náuseas")
            vomiting_active = st.checkbox("Vómitos activos")
            weight_loss = st.checkbox("Pérdida de peso o masa muscular")
            infection = st.checkbox("Posible infección/pielonefritis")
            obstruction = st.checkbox("Posible obstrucción urinaria")
            glomerular = st.checkbox("Sospecha de enfermedad glomerular")
            nephrotoxins = st.checkbox("Exposición a fármacos nefrotóxicos")
            calcium_blocker = st.checkbox("Recibe amlodipino u otro bloqueador de canales de calcio")

    # Classification functions keep the chronic and acute components separate.
    def ckdstage(creat: float, sdma_value: float, sp: str) -> tuple[int, int | None]:
        if sp == "Canino":
            c = 1 if creat < 1.4 else 2 if creat <= 2.7 else 3 if creat <= 5.0 else 4
            s = None if sdma_value <= 0 else 1 if sdma_value <= 17 else 2 if sdma_value <= 35 else 3 if sdma_value <= 54 else 4
        else:
            c = 1 if creat < 1.6 else 2 if creat <= 2.8 else 3 if creat <= 5.0 else 4
            s = None if sdma_value <= 0 else 1 if sdma_value <= 17 else 2 if sdma_value <= 25 else 3 if sdma_value <= 38 else 4
        return c, s

    creat_stage, sdma_stage = ckdstage(current_creat, sdma, species)
    final_stage = max(creat_stage, sdma_stage or creat_stage)
    delta = current_creat - baseline_creat if baseline_creat > 0 else None
    acute_signal = acute_48h
    oliguria_signal = oliguria or (urine_output > 0 and urine_output < 1.0)
    possible_acute_overlay = mode == "ERC estable" and (acute_signal or oliguria_signal or volume_overload or obstruction)
    if current_creat < 1.6:
        aki_grade = "I" if acute_signal else "No asignable"
    elif current_creat <= 2.5:
        aki_grade = "II"
    elif current_creat <= 5.0:
        aki_grade = "III"
    elif current_creat <= 10.0:
        aki_grade = "IV"
    else:
        aki_grade = "V"

    # Issue flags with disease-specific context.
    upc_threshold = 0.5 if species == "Canino" else 0.4
    ckd_stage_for_decisions = int(prior_stage[-1]) if mode == "Agudización de ERC" and prior_stage != "No conocido" else final_stage if mode == "ERC estable" else None
    if species == "Canino":
        proteinuria_threshold_met = ckd_stage_for_decisions is not None and ((ckd_stage_for_decisions >= 2 and upc > 0.5) or (ckd_stage_for_decisions == 1 and upc >= 1.0))
    else:
        proteinuria_threshold_met = ckd_stage_for_decisions is not None and upc > 0.4
    proteinuric = proteinuria_threshold_met and upc_persistent and ckd_confirmed and mode != "LRA / cambio agudo"
    hypertensive = (sbp >= 160 and bp_confirmed) or tod
    severely_hypertensive = sbp >= 180 or tod
    phosphorus_stage = ckd_stage_for_decisions
    stage_eligible_for_phosphorus = phosphorus_stage is not None and mode in {"ERC estable", "Agudización de ERC"} and ckd_confirmed and (mode != "ERC estable" or stable_hydrated)
    phosphorus_target = (4.6 if species == "Canino" else 4.5) if phosphorus_stage == 2 else 5.0 if phosphorus_stage == 3 else 6.0 if phosphorus_stage == 4 else None
    hyperphos = stage_eligible_for_phosphorus and phosphorus > 0 and phosphorus_target is not None and phosphorus > phosphorus_target
    acidotic_cat = species == "Felino" and mode == "ERC estable" and ckd_confirmed and bicarbonate > 0 and bicarbonate < 16
    anemia_threshold = (hct < 30 or (hct <= 35 and anemia_persistent)) if species == "Canino" else (hct < 25 or (hct <= 28 and anemia_persistent))
    anemia_threshold = anemia_threshold and ckd_confirmed and mode != "LRA / cambio agudo"

    # One shared issue list is consumed by treatment and follow-up panels.
    issues: list[dict[str, str]] = []
    def add_issue(title: str, status: str, action: str, evidence: str, monitoring: str, source: str, limit: str = "") -> None:
        issues.append({"title": title, "status": status, "action": action, "evidence": evidence, "monitoring": monitoring, "source": source, "limit": limit})

    def issue_category(title: str) -> str:
        if any(word in title.lower() for word in ("urgencia", "hospitalización", "sintomática")):
            return "Estabilización / derivación"
        if any(word in title.lower() for word in ("infección", "obstrucción", "glomerular", "nefrotóxica", "erc no confirmada", "lra /")):
            return "Diagnóstico / causa"
        if "gastrointestinales" in title.lower():
            return "Soporte sintomático / nutrición"
        if any(word in title.lower() for word in ("confirmada", "agudización")):
            return "Clasificación / contexto"
        return "Complicación tratable"

    if mode == "ERC estable":
        if not (ckd_confirmed and stable_hydrated and excluded_prepost):
            add_issue("Confirmar diagnóstico de ERC", "Pendiente de confirmar", "Antes de asignar un estadio, comprobar que los cambios renales persisten y que el paciente está estable e hidratado. Revisar causas prerrenales y posrenales; repetir creatinina/SDMA si hace falta.", "Guía IRIS: primero se confirma ERC y luego se estadifica en un paciente estable.", "Repetir creatinina/SDMA y evaluación renal según evolución; si el cambio es agudo, valorar LRA.", "https://www.iris-kidney.com/iris-staging-system")
        else:
            add_issue("ERC confirmada", f"Estadio IRIS {final_stage}", "Usar el estadio junto con signos, tendencias y complicaciones para priorizar intervenciones; estadio aislado no prescribe un fármaco.", "Guía IRIS 2026; creatinina/SDMA y evaluación individual.", "Reevaluar creatinina/SDMA y estado clínico tras cambios y longitudinalmente.", "https://www.iris-kidney.com/iris-guidelines-1")
    elif mode == "Agudización de ERC":
        add_issue("Agudización de ERC", f"Estadio basal conservado: {prior_stage}; componente agudo aparte", "No reclasificar la creatinina aguda como nuevo estadio de ERC. Evaluar lesión aguda, causas desencadenantes, volemia, diuresis y complicaciones.", "IRIS distingue ERC estable de lesión renal aguda/decompensación; consenso de LRA reconoce etiología y reversibilidad variables.", "Monitorización hospitalaria según gravedad; control tras alta en pocos días y luego seguimiento renal.", "https://www.iris-kidney.com/new-page-5")
    else:
        add_issue("LRA / cambio agudo", f"Grado IRIS orientativo {aki_grade}", "Investigar causas prerrenales, renales y posrenales; el grado por creatinina no predice por sí solo reversibilidad ni pronóstico.", "Consenso IRIS de mejores prácticas para LRA (2024), resumen IRIS 2026.", "Diuresis, peso y balance al menos dos veces al día en hospital; electrolitos inicialmente al menos dos veces al día según consenso.", "https://www.iris-kidney.com/new-page-5")
        if aki_grade in {"II", "III", "IV", "V"} or oliguria_signal or volume_overload or obstruction or high_k_confirmed:
            add_issue("Urgencia / hospitalización", "Prioridad alta", "Valoración hospitalaria y monitorización intensiva. Considerar consulta de nefrología/UCI; valorar terapia de reemplazo renal si complicaciones no se controlan médicamente.", "Consenso IRIS LRA; práctica basada en consenso y evidencia veterinaria limitada.", "Vigilancia de diuresis, balance, peso, PA, potasio, creatinina y ácido-base.", "https://www.iris-kidney.com/new-page-5")

    if proteinuric:
        add_issue("Proteinuria renal persistente", "Intervención a considerar", "Confirmar origen renal y persistencia; considerar dieta renal y bloqueo RAAS individualizado. No usar ACEI/ARB con deshidratación, hipovolemia, hipotensión, hiperpotasemia o LRA activa.", "Gato: consenso iCatCare 2026 para UPC >0,4; perro: ensayo Brown et al. 2020, con umbrales UPC >0,5 si azotémico y ≥1,0 si no azotémico.", "PA, creatinina y K a 1–2 semanas; UPC a 4 semanas y luego cada 3 meses si estable.", "https://pmc.ncbi.nlm.nih.gov/articles/PMC7694823/", "Evidencia e indicaciones varían por especie; combinación de dos bloqueadores RAAS empeoró azotemia en 4/13 perros del ensayo.")
    elif upc >= 0.2:
        add_issue("UPC limítrofe o aún sin confirmar", "Revisar antes de tratar", "Revisar el sedimento y descartar infección u otras causas. Repetir la UPC antes de considerar que existe proteinuria renal persistente.", "Consenso iCatCare 2026 en gatos y guía IRIS para subestadificación por UPC.", "Repetir UPC en muestras seriadas y revisar la presión arterial.", "https://www.iris-kidney.com/iris-staging-system")

    if hypertensive:
        add_issue("Hipertensión sistémica", "Intervención a considerar", "Si hay daño de órgano diana, tratar sin esperar repetición; en otro caso confirmar con lecturas estandarizadas. Elegir fármaco por especie, proteinuria, volumen y comorbilidades.", "Consenso ACVIM 2018 y iCatCare 2026; ambas describen manejo individualizado.", "Reevaluar PA a 1–2 semanas tras inicio/ajuste; evitar hipotensión y vigilar creatinina/electrolitos si bloqueo RAAS.", "https://pubmed.ncbi.nlm.nih.gov/30353952/", "La dosis depende de gravedad, respuesta y comorbilidades; una medición aislada puede ser artefacto.")
    if hyperphos:
        target = f"<{phosphorus_target:.1f}"
        add_issue("Hiperfosfatemia", "Por encima del objetivo orientativo", f"Revisar dieta terapéutica renal y fósforo dietario; objetivo orientativo para {species.lower()}, estadio {phosphorus_stage}: {target} mg/dL. Si persiste fuera de objetivo tras 4–6 semanas de dieta renal, valorar quelante mezclado con comidas; seleccionar agente según calcio, ingesta y tolerancia.", "Guías IRIS por especie/estadio; consenso iCatCare 2026 para gatos.", "Fósforo y calcio 4–6 semanas tras cambio dietario/quelante, luego cada 12 semanas cuando estable.", "https://www.iris-kidney.com/iris-guidelines-1", "No se calcula dosis de quelante en esta versión: se titula a fósforo y cantidad ingerida; confirmar dosis en documento IRIS vigente por especie.")
    if low_k_confirmed:
        add_issue("Hipopotasemia", "Corregir causa y valorar reposición", "En gatos estables, el consenso describe dieta con más K y suplementación oral con gluconato/citrato potásico; acidosis favorece valorar citrato. Hipopotasemia grave/decompensada requiere hospitalización y KCl IV monitorizado. En perros no se genera dosis renal con esta fuente.", "Consenso iCatCare 2026 para gatos; recomendación de consenso, respuesta individual.", "Repetir K y función renal tras iniciar o ajustar; vigilar debilidad, ventroflexión cervical, arritmia y tránsito intestinal.", "https://journals.sagepub.com/doi/10.1177/1098612X261466553", "La pauta felina citada es mEq/gato, no mg/kg. No usar si K alto o no se dispone de control analítico.")
    if high_k_confirmed:
        add_issue("Hiperpotasemia", "Prioridad de evaluación", "Confirmar muestra/hemólisis; revisar función renal, diuresis, medicación y obstrucción. Valorar ECG y tratamiento urgente según concentración, cambios electrocardiográficos y estado clínico. La app no calcula medidas de emergencia.", "Consenso IRIS LRA; hiperpotasemia grave o no controlada puede requerir terapia renal sustitutiva.", "Potasio y ECG según gravedad; repetir tras cada intervención.", "https://www.iris-kidney.com/new-page-5", "No existe un umbral único independiente del laboratorio, ECG y presentación.")
    if acidotic_cat:
        add_issue("Acidosis metabólica felina", "Valorar corrección", "Revisar dieta renal y causa; el consenso permite considerar citrato potásico o bicarbonato oral para mantener HCO₃⁻ >16 mmol/L. Si hiperpotasemia, evitar la opción con potasio.", "Consenso iCatCare 2026; la pauta se apoya en consenso y literatura clínica, no en una comparación robusta de ensayos.", "HCO₃⁻, K, estado ácido-base y tolerancia digestiva tras ajuste.", "https://journals.sagepub.com/doi/10.1177/1098612X261466553", "La corrección debe basarse en gasometría/química y causa; evitar alcalosis y carga de sodio/potasio inapropiada.")
    if anemia_threshold:
        add_issue("Anemia asociada a ERC (posible)", "Investigar y valorar tratamiento", "IRIS 2026 sugiere tratar perros con HCT <30% o anemia persistente 30–35%; gatos <25% o persistente 25–28%. Antes de ESA/HIF-PHI buscar hierro bajo, sangrado, inflamación/infección, parásitos y otras causas.", "Guía IRIS 2026. La guía enumera opciones, pero el umbral no demuestra por sí solo causalidad renal.", "HCT/PCV y PA antes de cada dosis durante inducción; en mantenimiento cada 1–3 meses, además de hierro y efectos adversos.", "https://www.iris-kidney.com/iris-guidelines-1", "Dosis felina de darbepoetina se ofrece como pauta de consenso; perros: no se calcula en esta versión al no integrar una pauta IRIS 2026 específica verificada.")
    if anemia_symptomatic:
        add_issue("Anemia sintomática", "Evaluación urgente", "Valorar estabilidad hemodinámica y transfusión/soporte inmediato según signos y hematocrito; los estimulantes eritropoyéticos tardan días-semanas y no sustituyen la estabilización.", "IRIS anemia review describe transfusión como opción para anemia severa/sintomática y señala riesgos de sobrecarga y reacción transfusional.", "HCT/PCV, perfusión, PA, signos respiratorios y sobrecarga durante cualquier transfusión.", "https://www.iris-kidney.com/treatment-of-anemia-in-cats-with-ckd", "La app no calcula transfusión ni sustituye tipaje/pruebas de compatibilidad.")
    if nausea or vomiting_active or appetite or weight_loss:
        add_issue("Poco apetito, náuseas o vómitos", "Revisar causas y aliviar síntomas", "Revisar hidratación, estreñimiento, potasio, acidosis, anemia y dolor. En gatos hay opciones antieméticas y de apoyo al apetito; evitar supresores de ácido si no hay sospecha de ulceración.", "Consenso iCatCare 2026; ensayos en gatos con ERC IRIS 2–3 evaluaron maropitant y mirtazapina.", "Registrar ingesta, peso y vómitos; reevaluar respuesta y efectos adversos. Considerar soporte nutricional si persiste la hiporexia.", "https://journals.sagepub.com/doi/10.1177/1098612X261466553", "La evidencia citada es felina; no extrapolar dosis a perros.")
    if dehydration_present:
        add_issue("Deshidratación o volumen circulante bajo", "Corregir y reevaluar", "Valorar perfusión y causa, y corregir con vigilancia veterinaria. La deshidratación puede cambiar la interpretación renal y aumentar el riesgo de algunos fármacos, como los bloqueadores RAAS.", "Consenso IRIS para LRA y consenso iCatCare para ERC felina.", "Controlar peso, perfusión, hidratación, diuresis, presión arterial y signos de sobrecarga.", "https://www.iris-kidney.com/new-page-5")
    if oliguria_signal or volume_overload:
        add_issue("Diuresis muy baja o posible sobrecarga de líquidos", "Requiere valoración urgente", "No aumentes los fluidos automáticamente. Hace falta reevaluar perfusión y balance de líquidos; el equipo veterinario puede valorar hospitalización, especialista renal o terapia de reemplazo renal.", "Consenso IRIS para LRA; la sobrecarga de líquidos puede ser grave.", "En hospital, vigilar diuresis, peso, balance de líquidos y exploración al menos dos veces al día.", "https://www.iris-kidney.com/new-page-5")
    if infection or obstruction:
        add_issue("Infección u obstrucción posible", "Buscar causa tratable", "Completar urianálisis/cultivo e imagen según presentación; obstrucción urinaria requiere evaluación inmediata. No iniciar antibiótico o procedimiento automáticamente desde esta herramienta.", "IRIS recomienda diferenciar causas renales, prerrenales y posrenales antes de atribuir azotemia a ERC.", "Cultivo/imagen y respuesta clínica según diagnóstico.", "https://www.iris-kidney.com/iris-staging-system")
    if glomerular:
        add_issue("Sospecha de enfermedad glomerular", "Confirmar etiología antes de terapias específicas", "Cuantificar proteinuria, revisar albúmina, presión, sedimento, cultivo y causas infecciosas/sistémicas; valorar imagen, derivación y biopsia según riesgo. No iniciar inmunosupresión empírica desde esta regla.", "Consensos IRIS/ACVIM sobre enfermedad glomerular; la selección de inmunosupresión depende de diagnóstico etiológico y riesgo-beneficio.", "UPC, albúmina, PA, función renal y complicaciones trombóticas según caso.", "https://www.iris-kidney.com/iris-guidelines-1", "Esta versión no calcula inmunosupresores ni antitrombóticos por falta de indicación etiológica individual verificable.")
    if hypoalbuminemia_confirmed:
        albumin_text = f"Albúmina medida: {albumin:.2f} g/dL. " if albumin > 0 else ""
        add_issue("Hipoalbuminemia", "Investigar causa y riesgo de complicaciones", albumin_text + "Correlacionar con UPC, pérdidas gastrointestinales, función hepática e inflamación; si coexiste proteinuria marcada, valorar riesgo trombótico individual. No iniciar antitrombótico automáticamente.", "IRIS/ACVIM glomerular kidney disease recommendations; riesgo y tratamiento dependen de diagnóstico y paciente.", "Albúmina, UPC, edema/derrame y signos de tromboembolismo según evolución.", "https://www.iris-kidney.com/iris-guidelines-1", "No hay una dosis antitrombótica renal universal implementada; se requiere valoración individual y evidencia de indicación.")
    if nephrotoxins:
        add_issue("Exposición nefrotóxica", "Revisión farmacológica prioritaria", "Revisar indicación, exposición, alternativas, aclaramiento renal e interacciones; suspender/cambiar solo por decisión del veterinario responsable.", "Consenso IRIS LRA; estudios y guías de prevención de nefrotoxicidad.", "Creatinina y diuresis; en riesgo hospitalario, monitorización al menos diaria.", "https://www.iris-kidney.com/new-page-2")

    # A treatment plan is separate from the diagnostic/problem alerts above.
    therapy_plan: list[dict[str, str]] = []
    raas_hazard = (
        mode != "ERC estable" or not stable_hydrated
        or dehydration_present or hypotension or high_k_confirmed or nephrotoxins
        or oliguria_signal or volume_overload
    )
    raas_hazard_reasons = []
    if mode != "ERC estable":
        raas_hazard_reasons.append("hay un contexto de LRA/cambio agudo")
    if not stable_hydrated and not dehydration_present:
        raas_hazard_reasons.append("no se confirmó estabilidad e hidratación adecuadas")
    if dehydration_present:
        raas_hazard_reasons.append("se marcó deshidratación/hipovolemia")
    if hypotension:
        raas_hazard_reasons.append("se marcó hipotensión/perfusión inadecuada")
    if high_k_confirmed:
        raas_hazard_reasons.append("se marcó hiperpotasemia")
    if nephrotoxins:
        raas_hazard_reasons.append("se registró exposición nefrotóxica")
    if oliguria_signal:
        raas_hazard_reasons.append("la diuresis está por debajo de 1 mL/kg/h o se marcó oliguria/anuria")
    if volume_overload:
        raas_hazard_reasons.append("se marcó posible sobrecarga de volumen")
    urgent_case = (
        (mode != "ERC estable" and aki_grade in {"II", "III", "IV", "V"})
        or oliguria_signal or volume_overload or obstruction
        or anemia_symptomatic or hypotension or (sbp > 200) or tod
    )
    if urgent_case:
        urgent_reasons = []
        if oliguria_signal:
            daily_urine = urine_output * weight * 24 if urine_output > 0 else 0
            urgent_reasons.append(
                f"diuresis {urine_output:.2f} mL/kg/h ({daily_urine:.0f} mL/24 h)" if urine_output > 0
                else "oliguria/anuria marcada"
            )
        if volume_overload:
            urgent_reasons.append("posible sobrecarga de líquidos")
        if obstruction:
            urgent_reasons.append("posible obstrucción urinaria")
        if hypotension:
            urgent_reasons.append("hipotensión/perfusión inadecuada")
        if high_k_confirmed:
            urgent_reasons.append(f"potasio alto ({potassium:.1f} mmol/L) según el laboratorio")
        if anemia_symptomatic:
            urgent_reasons.append("anemia con signos clínicos")
        if mode != "ERC estable" and aki_grade in {"II", "III", "IV", "V"}:
            urgent_reasons.append(f"LRA de grado orientativo {aki_grade}")
        if tod or sbp >= 180:
            urgent_reasons.append(f"presión sistólica {sbp} mmHg (confirmada: {'sí' if bp_confirmed else 'no'}; daño de órgano diana: {'sí' if tod else 'no'})")
        therapy_plan.append({
            "title": "Prioridad inmediata",
            "action": "Valoración hospitalaria prioritaria por " + "; ".join(urgent_reasons) + ". En la evaluación inicial: confirmar la medición de diuresis y el peso, revisar perfusión/volemia y medicación, descartar obstrucción con imagen cuando proceda y obtener tendencia de creatinina, urea y electrolitos; ECG si hay hiperpotasemia. Si se confirma hipertensión marcada, buscar daño ocular/neurológico y tratar bajo monitorización. No aumentar fluidos para forzar diuresis; valorar nefrología/terapia renal sustitutiva si las complicaciones no se controlan.",
            "why": "Se activa por los hallazgos concretos del paciente: " + "; ".join(urgent_reasons) + ". La diuresis baja y la presión alta cambian la seguridad de fluidos y fármacos.",
            "monitor": "En hospital: entradas/salidas y diuresis horarias; peso y balance cada 6–12 h durante fluidoterapia; presión seriada; creatinina, potasio y estado ácido-base según gravedad. Revalorar el plan después de cada intervención.",
            "source": "https://doi.org/10.1016/j.tvjl.2024.106068",
        })
    if possible_acute_overlay:
        acute_sign = "oliguria/anuria" if oliguria_signal else "cambio agudo de creatinina" if acute_signal else "sobrecarga/obstrucción posible"
        therapy_plan.append({
            "title": "El contexto marcado no parece estable",
            "action": f"Seleccionaste «ERC estable», pero registraste {acute_sign}. Evalúa un componente agudo aparte o cambia el contexto a LRA/agudización; conserva el estadio basal si ya existe y no interpretes el resultado como progresión crónica hasta estabilizar.",
            "why": "La diuresis baja, la sobrecarga, la obstrucción o el aumento reciente de creatinina requiere evaluar el momento y la causa.",
            "monitor": "Tendencia de creatinina, diuresis, hidratación/volemia y urianálisis; imagen/cultivo según sospecha.",
            "source": "https://doi.org/10.1016/j.tvjl.2024.106068",
        })
    if mode == "ERC estable" and not (ckd_confirmed and stable_hydrated and excluded_prepost) and not possible_acute_overlay:
        therapy_plan.append({
            "title": "Primero confirmar ERC y estabilidad",
            "action": "No iniciar un plan farmacológico específico de ERC todavía. Confirmar persistencia, hidratación y exclusión de causas prerrenales/posrenales; después asignar estadio y tratar complicaciones demostradas.",
            "why": "Los datos actuales no confirman todos los requisitos para interpretar ERC estable.",
            "monitor": "Creatinina/SDMA, urianálisis y estado de hidratación; repetir según evolución.",
        })
    if mode == "ERC estable" and ckd_confirmed and stable_hydrated and excluded_prepost:
        therapy_plan.append({
            "title": f"Cuidados de base para ERC IRIS {final_stage}",
            "action": "Acordar dieta renal y soporte nutricional según apetito, peso y tolerancia; mantener acceso a agua y tratar las complicaciones identificadas abajo. El estadio por sí solo no determina un fármaco.",
            "why": "ERC registrada como confirmada, estable e hidratada; adaptar el manejo a especie, estadio y problemas concurrentes.",
            "monitor": "Peso y condición corporal, apetito, creatinina/SDMA, fósforo, UPC y presión arterial según hallazgos y cambios terapéuticos.",
        })
    if mode in {"LRA / cambio agudo", "Agudización de ERC"}:
        therapy_plan.append({
            "title": "Manejo del componente agudo",
            "action": "Investigar y tratar la causa desencadenante; reevaluar perfusión, balance de líquidos y diuresis antes de pautar fluidos. En agudización, conservar el estadio renal basal y registrar por separado la lesión aguda.",
            "why": f"Contexto: {mode}; creatinina actual {current_creat:.2f} mg/dL; grado de LRA orientativo {aki_grade}; aumento ≥0,3 mg/dL en 48 h: {'sí' if acute_signal else 'no confirmado'}.",
            "monitor": "Diuresis, peso/balance, creatinina, electrolitos y presión con frecuencia acorde a la gravedad; control tras el alta.",
        })
    if proteinuric:
        meds = "telmisartán o benazepril" if species == "Felino" else "telmisartán o enalapril"
        proteinuria_action = (
            "No iniciar ahora un inhibidor RAAS porque " + "; ".join(raas_hazard_reasons) + ". "
            "Resolver esos factores y volver a valorar el bloqueo RAAS con control de presión, creatinina y potasio."
            if raas_hazard else
            f"Valorar dieta renal y bloqueo RAAS con {meds}, según presión, potasio, hidratación y tolerancia. Evitar combinar ACEI y ARB de forma rutinaria."
        )
        therapy_plan.append({
            "title": "Proteinuria renal persistente",
            "action": proteinuria_action,
            "why": f"UPC {upc:.2f} con persistencia confirmada y criterio de intervención registrado para {species.lower()}.",
            "monitor": "Presión, creatinina y potasio a 1–2 semanas; UPC aproximadamente a 4 semanas y ajustar por respuesta.",
        })
    if dehydration_present or hypotension:
        therapy_plan.append({
            "title": "Perfusión e hidratación",
            "action": "Valorar volumen circulante y causa; corregir bajo vigilancia individualizada. Posponer bloqueo RAAS mientras exista deshidratación, hipovolemia o hipotensión. Si hay oliguria o sobrecarga, no administrar fluidos a ciegas.",
            "why": f"Deshidratación identificada: {'sí, estimada en ' + format(dehydration, '.1f') + '%' if dehydration_present else 'no'}; perfusión inadecuada marcada: {'sí' if hypotension else 'no'}.",
            "monitor": "Perfusión, presión arterial, peso, balance de líquidos y diuresis.",
        })
    if hypertensive:
        hypertension_risks = []
        if mode != "ERC estable":
            hypertension_risks.append("hay un contexto de lesión renal aguda")
        if not stable_hydrated and not dehydration_present:
            hypertension_risks.append("no se confirmó estabilidad e hidratación adecuadas")
        if oliguria_signal:
            hypertension_risks.append("hay oliguria/anuria")
        if volume_overload:
            hypertension_risks.append("se sospecha sobrecarga de líquidos")
        if dehydration_present:
            hypertension_risks.append("se marcó deshidratación/hipovolemia")
        if hypotension:
            hypertension_risks.append("se marcó perfusión inadecuada")
        if high_k_confirmed:
            hypertension_risks.append("hay hiperpotasemia")
        if nephrotoxins:
            hypertension_risks.append("se registró exposición nefrotóxica")

        if sbp >= 180 and bp_confirmed and not tod:
            hydralazine_start, hydralazine_high = 0.5 * weight, 2 * weight
            hydralazine_reference = (
                f"El consenso ACVIM describe hidralazina oral 0,5–2 mg/kg cada 12 h para hipertensión marcada sin daño agudo de órgano diana; "
                f"la referencia de inicio bajo es 0,5 mg/kg = {hydralazine_start:.2f} mg por toma cada 12 h; el rango publicado para {weight:.2f} kg es {hydralazine_start:.2f}–{hydralazine_high:.2f} mg por toma. "
            )
            if hypertension_risks:
                antihypertensive = (
                    hydralazine_reference + "**Referencia aplazada, no pauta para iniciar ahora**: "
                    + "; ".join(hypertension_risks)
                    + ". En este paciente, primero valorar de urgencia volemia/función renal y la necesidad de tratamiento antihipertensivo supervisado; si se trata, reducir la presión gradualmente y monitorizar. No usar este cálculo como orden."
                )
            else:
                antihypertensive = (
                    hydralazine_reference + "Si el veterinario elige esta opción, comenzar y titular bajo controles frecuentes de presión y perfusión. "
                    "La referencia no reemplaza la selección clínica del fármaco."
                )
        elif tod:
            antihypertensive = "Hay daño de órgano diana: tratar como posible urgencia hipertensiva en un centro con monitorización; la calculadora no propone una pauta oral para esta situación."
        elif raas_hazard:
            antihypertensive = (
                "No calcular ni iniciar telmisartán/benazepril ahora porque " + "; ".join(raas_hazard_reasons)
                + ". Resolver/reevaluar estos factores y repetir presión; después seleccionar fármaco según la causa y los riesgos."
            )
        else:
            if species == "Felino":
                aml_low, aml_high = 0.125 * weight, 0.25 * weight
                telmi_amount = 2 * weight
                antihypertensive = (
                    f"Referencias felinas del consenso: amlodipino 0,125–0,25 mg/kg PO cada 24 h "
                    f"({aml_low:.2f}–{aml_high:.2f} mg por toma para este peso) o telmisartán 2 mg/kg PO cada 24 h "
                    f"({telmi_amount:.2f} mg por toma). Elegir según proteinuria, perfusión, potasio y respuesta; no combinar sin indicación."
                )
            else:
                telmi_amount = 1 * weight
                antihypertensive = (
                    f"Referencia ACVIM canina: telmisartán 1 mg/kg PO cada 24 h = {telmi_amount:.2f} mg por toma para este peso. "
                    "Confirmar indicación y causa secundaria; individualizar y vigilar perfusión, creatinina y potasio. No iniciar si aparece oliguria, hipovolemia o hiperpotasemia."
                )
        therapy_plan.append({
            "title": "Hipertensión sistólica de alto riesgo" if sbp >= 180 else "Hipertensión confirmada o daño de órgano diana",
            "action": antihypertensive,
            "why": f"Presión sistólica registrada: {sbp} mmHg; confirmación seriada: {'sí' if bp_confirmed else 'no'}; daño de órgano diana: {'sí' if tod else 'no'}.",
            "monitor": "Si inicia tratamiento: presión y perfusión frecuentes al principio; evitar descensos bruscos. Repetir creatinina y potasio según el fármaco.",
            "source": "https://pmc.ncbi.nlm.nih.gov/articles/PMC6271319/",
        })
    if hyperphos:
        therapy_plan.append({
            "title": "Fósforo por encima del objetivo del estadio",
            "action": "Revisar transición a dieta renal y fósforo ingerido. Si sigue sobre objetivo tras 4–6 semanas, valorar quelante administrado con las comidas; no hay cálculo de dosis de quelante en esta versión.",
            "why": f"Fósforo {phosphorus:.1f} mg/dL; objetivo orientativo para estadio {phosphorus_stage}: <{phosphorus_target:.1f} mg/dL.",
            "monitor": "Fósforo y calcio 4–6 semanas después del cambio; luego cada 12 semanas si está estable.",
        })
    if low_k_confirmed:
        action = "En gatos estables, valorar aporte dietario y suplementación oral con gluconato/citrato potásico; si también hay acidosis puede considerarse citrato. En perros, corregir la causa y ajustar suplementación con el intervalo del laboratorio; esta app no calcula dosis renal canina."
        if species == "Felino":
            action = "En gatos estables, valorar aporte dietario y suplementación oral con gluconato/citrato potásico; si también hay acidosis puede considerarse citrato. Evitar si el potasio está alto."
        therapy_plan.append({
            "title": "Potasio bajo",
            "action": action,
            "why": "Se marcó potasio bajo según el intervalo del laboratorio.",
            "monitor": "Repetir potasio y función renal tras iniciar o cambiar la suplementación.",
        })
    if high_k_confirmed:
        therapy_plan.append({
            "title": "Potasio alto",
            "action": "Confirmar que la muestra es válida y revisar diuresis, obstrucción, función renal y fármacos. La urgencia y el tratamiento dependen de la concentración, ECG y estado del paciente; esta app no calcula tratamiento de emergencia.",
            "why": f"Potasio registrado: {potassium:.1f} mmol/L; marcado como alto según el intervalo del laboratorio.",
            "monitor": "Potasio y ECG según gravedad; repetir tras cada intervención.",
        })
    if acidotic_cat:
        therapy_plan.append({
            "title": "Acidosis metabólica felina",
            "action": "Revisar dieta y causa; el consenso felino contempla citrato potásico o bicarbonato oral. Evitar citrato si hay hiperpotasemia y ajustar según analítica.",
            "why": f"Bicarbonato/CO₂ total registrado: {bicarbonate:.1f} mmol/L.",
            "monitor": "Bicarbonato/CO₂ total, potasio y tolerancia tras iniciar o ajustar.",
        })
    if anemia_threshold and not anemia_symptomatic:
        therapy_plan.append({
            "title": "Anemia persistente compatible con ERC",
            "action": "Antes de un estimulante eritropoyético, investigar hierro bajo, sangrado, inflamación y otras causas corregibles. Si persiste y es clínicamente significativa, valorar darbepoetina con monitorización de presión y hematocrito; revisar el cálculo de referencia abajo.",
            "why": f"Hematocrito registrado: {hct:.1f}%; la decisión también depende de signos y causas concurrentes.",
            "monitor": "Hematocrito y presión antes de cada dosis durante inducción; hierro y efectos adversos.",
        })
    if nausea or vomiting_active or appetite or weight_loss:
        if species == "Felino":
            action = (
                "Revisar causas y valorar mirtazapina para apetito/náusea según estadio. Evitar maropitant si recibe un bloqueador de canales de calcio; la ficha técnica describe interacción. Las pautas felinas disponibles están abajo."
                if calcium_blocker else
                "Tratar causas corregibles y valorar antiemético (maropitant) o apoyo del apetito (mirtazapina) según síntoma y estadio. Las pautas felinas disponibles y su cálculo están abajo."
            )
        elif vomiting_active and calcium_blocker:
            action = "Revisar la causa del vómito y el tratamiento actual. La ficha técnica de maropitant advierte que no debe combinarse con bloqueadores de canales de calcio; seleccionar otra opción con el veterinario."
        elif vomiting_active:
            action = "Revisar la causa del vómito y valorar control sintomático. Para vómito activo, la ficha técnica española de maropitant ofrece una pauta concreta; el cálculo individual aparece abajo. No sustituye la investigación de obstrucción, toxinas u otras causas."
        else:
            action = "Revisar hidratación, náuseas, dolor, estreñimiento, dieta y causas concurrentes. Sin vómito activo, no se activa una pauta antiemética canina de ficha técnica; individualizar el tratamiento según el síntoma y el diagnóstico."
        therapy_plan.append({
            "title": "Control de náuseas y nutrición",
            "action": action,
            "why": "Se registraron signos digestivos, baja ingesta o pérdida de peso.",
            "monitor": "Ingesta, vómitos, peso y masa muscular; reevaluar respuesta y tolerancia.",
        })
    if species == "Canino" and vomiting_active and not calcium_blocker:
        injectable_mg = weight * 1.0
        injectable_ml = injectable_mg / 10.0
        oral_mg = weight * 2.0
        therapy_plan.append({
            "title": "Vómito activo: maropitant, dosis de ficha técnica",
            "action": f"Solución inyectable: 1 mg/kg SC o IV cada 24 h = {injectable_mg:.2f} mg ({injectable_ml:.2f} mL si el producto es de 10 mg/mL), hasta 5 días. Comprimidos: 2 mg/kg PO cada 24 h = {oral_mg:.2f} mg por toma; la ficha técnica permite hasta 14 días. Son pautas etiquetadas para vómito canino, no estudios de dosificación específicos para ERC. El veterinario debe elegir presentación/vía y revisar la ficha local; no combinar maropitant con antagonistas de canales de calcio.",
            "why": f"Se marcó vómito activo en un perro de {weight:.2f} kg.",
            "monitor": "Vómitos e ingesta; investigar y tratar la causa. Vigilar efectos adversos y revisar interacciones, especialmente si recibe amlodipino.",
            "source": "https://www.zoetis.es/_locale-assets/spc/cerenia-inyectable.pdf",
            "source2": "https://www.zoetis.es/_locale-assets/spc/cerenia-comprimidos.pdf",
        })
    elif species == "Canino" and vomiting_active and calcium_blocker:
        therapy_plan.append({
            "title": "Vómito activo con bloqueador de canales de calcio",
            "action": "La ficha técnica de maropitant indica que no debe combinarse con antagonistas de canales de calcio. Se marcó tratamiento actual con amlodipino u otro bloqueador: no mostrar el cálculo de maropitant; elegir una alternativa antiemética con el veterinario.",
            "why": "Interacción marcada en los datos del paciente.",
            "monitor": "Revisar lista completa de medicación y controlar vómitos, ingesta y estado renal.",
            "source": "https://www.zoetis.es/_locale-assets/spc/cerenia-inyectable.pdf",
        })
    if infection or obstruction or glomerular:
        suspected = ", ".join(name for flag, name in [(infection, "infección"), (obstruction, "obstrucción"), (glomerular, "enfermedad glomerular")] if flag)
        therapy_plan.append({
            "title": "Tratar la causa cuando se confirme",
            "action": f"Investigar primero: {suspected}. Usar cultivo/imagen u otras pruebas según el caso; elegir tratamiento dirigido a la causa y evitar antibióticos o inmunosupresión empíricos sin diagnóstico.",
            "why": "Se indicó sospecha clínica, todavía no equivale a diagnóstico confirmado.",
            "monitor": "Repetir pruebas específicas de la causa y función renal según tratamiento.",
        })
    if nephrotoxins:
        therapy_plan.append({
            "title": "Revisar posibles nefrotóxicos",
            "action": "Revisar necesidad, alternativas, dosis y aclaramiento renal de cada fármaco; cualquier suspensión o cambio debe decidirlo el veterinario responsable.",
            "why": "Se registró exposición a un fármaco potencialmente nefrotóxico.",
            "monitor": "Creatinina, diuresis y electrolitos según medicamento y riesgo.",
        })

    # Clinical blocks.
    t_plan, t_issues, t_classification, t_evidence, t_followup = st.tabs(["1 · Plan y dosis", "2 · Alertas y problemas", "3 · Clasificación", "4 · Evidencia", "5 · Seguimiento"])
    with t_classification:
        st.subheader("Diagnóstico y clasificación")
        if mode == "ERC estable":
            if species == "Canino":
                cr_stage = 1 if current_creat < 1.4 else 2 if current_creat <= 2.7 else 3 if current_creat <= 5.0 else 4
                sdma_thresholds = "≤17 / 18–35 / 36–54 / >54 µg/dL"
            else:
                cr_stage = 1 if current_creat < 1.6 else 2 if current_creat <= 2.8 else 3 if current_creat <= 5.0 else 4
                sdma_thresholds = "≤17 / 18–25 / 26–38 / >38 µg/dL"
            cr_ranges = "<1,4 / 1,4–2,7 / 2,8–5,0 / >5,0 mg/dL" if species == "Canino" else "<1,6 / 1,6–2,8 / 2,9–5,0 / >5,0 mg/dL"
            st.markdown(f"- Estadio por creatinina: **IRIS {cr_stage}**. Cortes I–IV de creatinina: {cr_ranges}. Cortes de SDMA por estadio: {sdma_thresholds}.")
            if sdma > 0:
                st.markdown(f"- Estadio por SDMA: **IRIS {sdma_stage}**; clasificación de apoyo conservadora: **IRIS {final_stage}**.")
                if sdma_stage != cr_stage:
                    st.warning("Creatinina y SDMA discrepan. Considerar masa muscular, ensayo de laboratorio, hidratación y repetir en 2–4 semanas; si persiste, IRIS aconseja considerar el estadio superior.")
            if ckd_confirmed and stable_hydrated and excluded_prepost:
                st.success(f"ERC estable: estadio IRIS {final_stage} · UPC {'proteinúrico' if proteinuric else 'limítrofe/no confirmado' if upc >= 0.2 else 'no proteinúrico'} · PA {'hipertensa' if hypertensive else 'sin hipertensión confirmada'}.")
            else:
                st.error("La app no valida un estadio final: confirma ERC, estabilidad/hidratación y exclusión de causas prerrenales/posrenales.")
            st.caption("En perros, estadio 2 llega hasta 2,7 mg/dL en la revisión IRIS vigente. En gatos, estadio 2 llega hasta 2,8 mg/dL. Estadio 1 requiere evidencia renal adicional; el valor aislado no diagnostica ERC.")
            if usg > 0:
                st.caption(f"USG ingresada: {usg:.3f}. Interpretar con hidratación, glucosuria, fármacos y contexto; por sí sola no confirma ERC.")
        else:
            st.write(f"- Creatinina basal: {baseline_creat:g} mg/dL; actual: {current_creat:.2f} mg/dL; cambio: {delta:+.2f} mg/dL" if delta is not None else f"- Sin basal registrada; creatinina actual {current_creat:.2f} mg/dL.")
            st.write(f"- Cambio ≥0,3 mg/dL en 48 h: **{'confirmado' if acute_signal else 'no confirmado'}**" + (f"; diferencia aritmética vs basal {delta:+.2f} mg/dL." if delta is not None else ".") + f" Grado LRA orientativo por creatinina: **{aki_grade}**.")
            if mode == "Agudización de ERC":
                st.info(f"Conservar el estadio basal {prior_stage}; registrar por separado el componente agudo. Un grado LRA no sustituye la etiología ni estima reversibilidad.")
            if aki_grade == "I" and not acute_signal:
                st.warning("No hay criterio de cambio agudo documentado para asignar grado I. Revisar tendencia, diuresis y urianálisis.")
            if oliguria_signal or volume_overload or obstruction or high_k_confirmed or aki_grade in {"II", "III", "IV", "V"}:
                st.error("Criterios de valoración urgente/hospitalaria. No usar la calculadora de fluidos para forzar diuresis.")
        st.markdown("**Subestadificación:** UPC y presión deben interpretarse con mediciones repetidas; la presencia de daño de órgano diana modifica la urgencia.")
    with t_issues:
        st.subheader("Alertas y siguientes pasos")
        st.caption("Cada aviso explica qué conviene revisar. Abre «Por qué aparece» para consultar la fuente y sus límites.")
        if not issues:
            st.info("No hay suficientes hallazgos ingresados para generar alertas específicas. Completa laboratorios y signos clínicos.")
        for issue in issues:
            with st.container(border=True):
                st.markdown(f"#### {issue['title']}")
                st.caption(issue["status"])
                st.markdown("**Siguiente paso**")
                st.write(issue["action"])
                with st.expander("Por qué aparece · fuente y precauciones"):
                    st.write(issue["evidence"])
                    if issue["limit"]:
                        st.warning(issue["limit"])
                    st.markdown(f"[Consultar fuente]({issue['source']})")
    with t_plan:
        st.subheader("Plan terapéutico individualizado")
        st.caption("Esta es la primera pestaña y reúne las acciones clínicas y los cálculos de dosis habilitados por los datos. Las alertas diagnósticas y sus fuentes están en la pestaña siguiente.")
        if urgent_case:
            st.error("Prioridad alta: atender primero la estabilización y las complicaciones urgentes.")
        if therapy_plan:
            for item in therapy_plan:
                with st.container(border=True):
                    st.markdown(f"#### {item['title']}")
                    st.write(item["action"])
                    st.caption(f"Por qué se incluye: {item['why']}")
                    st.caption(f"Control propuesto: {item['monitor']}")
                    if item.get("source"):
                        st.markdown(f"[Ficha/fuente]({item['source']})")
                    if item.get("source2"):
                        st.markdown(f"[Ficha de la presentación oral]({item['source2']})")
        else:
            st.info("Con los datos actuales no aparece una intervención farmacológica específica. Revisa que el perfil, las mediciones y los problemas clínicos estén completos.")

        st.markdown("### Fluidoterapia conectada con este paciente")
        st.caption(f"Usa el mismo paciente del módulo superior: {species.lower()}, {weight:.2f} kg. El módulo calcula componentes y volúmenes; no elige solución ni prescribe una tasa automáticamente.")
        if oliguria_signal or volume_overload:
            st.error("**No uses el total combinado calculado arriba como pauta.** La oliguria/anuria o la posible sobrecarga requieren valoración urgente, balance estricto y reevaluación de perfusión. No administres fluidos para forzar diuresis.")
            st.write("En pacientes renales con diuresis muy baja, el exceso de fluidos puede empeorar edema e hipertensión. Primero determina si está hipovolémico, euvolémico o sobrecargado; la calculadora basada en peso no puede decidirlo.")
            if urine_output > 0:
                st.write(f"Dato introducido: **{urine_output:.2f} mL/kg/h = {format_volume(urine_output * weight * 24)} mL/24 h**. Regístralo en el balance y no lo cuentes dos veces como pérdida.")
            st.info("Si ya está euvolémico, el consenso IRIS plantea ajustar el aporte a las pérdidas continuas medidas (orina, digestivas e insensibles); en anuria, no se repone una pérdida urinaria inexistente. El exceso de fluido no aumenta por sí mismo la filtración renal. Por eso no se muestra una tasa total recomendada en este caso.")
            st.caption("Vigilar balance de entradas/salidas y peso cada 6–12 h durante fluidoterapia, junto con perfusión y signos de sobrecarga.")
        elif mode in {"LRA / cambio agudo", "Agudización de ERC"}:
            st.warning("En LRA o agudización de ERC, interpreta el resultado superior solo como aritmética inicial. Prescribe en un entorno con capacidad de medir entradas/salidas, peso, diuresis, presión y electrolitos; revisa el balance con frecuencia y evita diuresis forzada.")
            if plan_type == "Shock (resucitación)":
                with st.expander("Ver componentes calculados (referencia, no pauta)"):
                    st.write(f"Mantenimiento: {format_volume(maintenance_rate)} mL/h · Déficit: {format_volume(replacement_rate)} mL/h · Pérdidas introducidas: {format_volume(losses_rate)} mL/h · Total continuo aritmético: {format_volume(combined_rate)} mL/h.")
        elif hypotension:
            st.warning("La hipotensión requiere determinar si responde a volumen y buscar su causa. El cálculo de mantenimiento/reposición no sustituye una valoración de shock; no repitas bolos sin reevaluar respuesta y perfusión.")
        elif dehydration_present and dehydration > 0:
            fluid_columns = st.columns(4)
            fluid_columns[0].metric("Déficit estimado", f"{format_volume(deficit_ml)} mL", f"{dehydration:.1f}% · reponer en {replacement_hours} h")
            fluid_columns[1].metric("Mantenimiento", f"{format_volume(maintenance_rate)} mL/h")
            fluid_columns[2].metric("Pérdidas estimadas", f"{format_volume(losses_rate)} mL/h")
            fluid_columns[3].metric("Total aritmético", f"{format_volume(combined_rate)} mL/h", f"{total_ml_per_kg_hour:.2f} mL/kg/h")
            st.info("Estimación inicial, no una orden. Confirmar porcentaje de deshidratación, perfusión, tipo y vía de solución; ajustar según reevaluación. En enfermedad renal, revisar balance y peso estrechamente.")
        elif dehydration_present:
            st.warning("Marcaste deshidratación/hipovolemia, pero el porcentaje estimado sigue en 0%. Completa la estimación en el módulo superior antes de interpretar el déficit.")
        else:
            fluid_columns = st.columns(3)
            fluid_columns[0].metric("Déficit seleccionado", "0 mL", "No se marcó deshidratación")
            fluid_columns[1].metric("Mantenimiento calculado", f"{format_volume(maintenance_rate)} mL/h")
            fluid_columns[2].metric("Pérdidas estimadas", f"{format_volume(losses_rate)} mL/h")
            st.info("Sin deshidratación identificada, no se añade reposición de déficit. Valorar primero agua por vía oral/enteral si el paciente puede recibirla; los fluidos IV se usan solo si hay una indicación y con un objetivo definido.")
        if high_k_confirmed:
            st.warning("El cálculo de fluidos no trata la hiperpotasemia ni selecciona una solución apropiada. Confirmar el potasio, valorar ECG y elegir fluidos/electrolitos según el caso.")
        if hypotension and dehydration_present and not (oliguria_signal or volume_overload):
            bolus_range = (10, 20) if species == "Canino" else (5, 10)
            st.warning(f"Si el veterinario confirma hipovolemia con hipoperfusión, el consenso IRIS de LRA describe cristaloide isotónico balanceado en bolos de {bolus_range[0]}–{bolus_range[1]} mL/kg, con reevaluación de perfusión después de cada bolo. Elige «Shock» arriba solo si esa indicación está confirmada.")
            if plan_type == "Shock (resucitación)":
                in_range = bolus_range[0] <= bolus_ml_per_kg <= bolus_range[1]
                st.write(f"La calculadora está configurada en **{bolus_ml_per_kg:g} mL/kg**: **{format_volume(single_bolus_ml)} mL por bolo** para este paciente. {'Está dentro' if in_range else 'Queda fuera'} del rango del consenso; confirma la dosis antes de usarla. Revalora antes de repetir.")
            else:
                st.caption("El volumen de déficit de deshidratación no es lo mismo que un bolo de resucitación.")
        if urine_output > 0:
            urine_ml_day = urine_output * weight * 24
            if not (oliguria_signal or volume_overload):
                st.caption(f"La diuresis medida equivale a {format_volume(urine_ml_day)} mL/24 h para este peso. Si el equipo decide contabilizarla como pérdida continua, introdúcela en el panel superior y evita contarla dos veces.")
        if hypertensive:
            st.caption("La hipertensión por sí sola no demuestra deshidratación ni es una indicación para aumentar fluidos.")
        st.markdown("[Ir al módulo superior de fluidoterapia](#calculadora-fluidoterapia) · [AAHA: fluidoterapia en pacientes enfermos](https://www.aaha.org/resources/2024-aaha-fluid-therapy-guidelines-for-dogs-and-cats/section-5-fluid-therapy-in-ill-patients/) · [AAHA: prevención de sobrecarga](https://www.aaha.org/resources/2024-aaha-fluid-therapy-guidelines-for-dogs-and-cats/section-6-fluid-overload/) · [Consenso IRIS de LRA](https://doi.org/10.1016/j.tvjl.2024.106068)")

        st.markdown("### Pautas farmacológicas de referencia")
        st.caption("Se muestran solo opciones con una indicación activa en los datos introducidos. El veterinario decide si procede; el cálculo es aritmético, no una prescripción.")
        if mode != "ERC estable" or not stable_hydrated or dehydration_present:
            st.warning("Los cálculos se mantienen bloqueados hasta confirmar estabilidad clínica e hidratación adecuada.")
        elif not ckd_confirmed:
            st.caption("Las pautas específicas de ERC/proteinuria requieren ERC confirmada; las opciones para hipertensión se evalúan por separado.")
        options: dict[str, dict] = {}
        common_note = "Confirmación veterinaria, ficha técnica local, producto y monitorización requeridos."
        if species == "Felino":
            options = {
                "Telmisartán · proteinuria": dict(low=1, high=1, unit="mg/kg", interval="PO cada 24 h", kind="mass", issue="proteinuria", raas=True, source="Consenso iCatCare 2026; dosis 1 mg/kg/día para proteinuria felina.", evidence="Consenso de guía con referencias a ensayos clínicos; la publicación no asigna grado GRADE a esta dosis.", url="https://journals.sagepub.com/doi/10.1177/1098612X261466553", monitor="PA, creatinina y potasio a 1–2 semanas; UPC a 4 semanas; luego cada 3 meses si estable."),
                "Benazepril · proteinuria": dict(low=.25, high=.5, unit="mg/kg", interval="PO cada 12 h", kind="mass", issue="proteinuria", raas=True, source="Consenso iCatCare 2026: opción ACEI felina para proteinuria.", evidence="Consenso con datos de estudios clínicos; no se asigna nivel formal de certeza en la tabla de dosis.", url="https://journals.sagepub.com/doi/10.1177/1098612X261466553", monitor="PA, creatinina y potasio a 1–2 semanas; UPC a 4 semanas."),
                "Amlodipino · hipertensión": dict(low=.125, high=.25, unit="mg/kg", interval="PO cada 24 h", kind="mass", issue="hipertensión", raas=False, source="Consenso iCatCare 2026; opción felina de primera línea según gravedad y respuesta.", evidence="Guía/consenso; la dosis se apoya en estudios clínicos felinos.", url="https://journals.sagepub.com/doi/10.1177/1098612X261466553", monitor="PA a 1–2 semanas; vigilar hipotensión, debilidad, taquicardia y edema periférico."),
                "Telmisartán · hipertensión": dict(low=2, high=2, unit="mg/kg", interval="PO cada 24 h", kind="mass", issue="hipertensión", raas=True, source="Consenso iCatCare 2026; opción felina para hipertensión.", evidence="Guía/consenso basada en ensayos clínicos de hipertensión felina.", url="https://journals.sagepub.com/doi/10.1177/1098612X261466553", monitor="PA, creatinina y potasio a 1–2 semanas; vigilar hipotensión y empeoramiento de azotemia."),
                "Hidralazina · hipertensión marcada": dict(low=.5, high=2, unit="mg/kg", interval="PO cada 12 h; valorar dosis baja y titular", kind="mass", issue="hypertension_oral", raas=False, source="Consenso ACVIM 2018, opción oral para aumento marcado de presión sin daño agudo de órgano diana.", evidence="Recomendación de consenso; el manejo de hipertensión aguda se apoya en experiencia clínica y requiere reevaluación frecuente.", url="https://pmc.ncbi.nlm.nih.gov/articles/PMC6271319/", monitor="PA y perfusión frecuentes al inicio; vigilar taquicardia, hipotensión y función renal."),
                "Maropitant · náuseas/vómitos": dict(low=1, high=1, unit="mg/kg", interval="PO/SC/IV cada 24 h", kind="mass", issue="gastro", raas=False, source="Consenso iCatCare 2026; ensayo controlado en gatos con ERC IRIS 2–3 redujo vómitos.", evidence="Ensayo clínico placebo-controlado citado en consenso; beneficio probado para vómito en la población estudiada.", url="https://journals.sagepub.com/doi/10.1177/1098612X261466553", monitor="Vómitos, apetito, hidratación y dolor local si SC."),
                "Mirtazapina · apetito/náusea": dict(low=2, high=2, unit="mg/gato", interval="PO o transdérmica cada 24 h; considerar cada 48 h en ERC avanzada", kind="fixed", issue="gastro", raas=False, source="Consenso iCatCare 2026: 2 mg/gato; intervalo q48h puede reducir acumulación en ERC avanzada.", evidence="Ensayos controlados citados por consenso mostraron menor vómito y aumento de apetito/peso; la frecuencia q48h se apoya en farmacocinética/experiencia clínica.", url="https://journals.sagepub.com/doi/10.1177/1098612X261466553", monitor="Apetito, peso, vocalización/agitación y reacción cutánea si transdérmica."),
                "Citrato potásico · hipopotasemia": dict(low=1, high=4, unit="mEq/gato", interval="PO cada 12 h; ajustar a respuesta", kind="fixed", issue="potassium", raas=False, source="Consenso iCatCare 2026: 1–4 mEq/gato q12h en pacientes estables con hipopotasemia moderada-severa.", evidence="Recomendación de consenso; titulación por respuesta, no ensayo dosis-respuesta robusto.", url="https://journals.sagepub.com/doi/10.1177/1098612X261466553", monitor="Potasio, creatinina y signos neuromusculares/GI; evitar si hiperpotasemia."),
                "Citrato potásico · acidosis": dict(low=40, high=75, unit="mg/kg", interval="PO cada 12 h", kind="mass", issue="acidosis", raas=False, source="Consenso iCatCare 2026: citrato potásico 40–75 mg/kg q12h para mantener HCO₃⁻ >16 mmol/L.", evidence="Recomendación de consenso; la suplementación está en evaluación.", url="https://journals.sagepub.com/doi/10.1177/1098612X261466553", monitor="HCO₃⁻/CO₂ total, potasio y estado ácido-base; evitar si hiperpotasemia."),
                "Bicarbonato sódico · acidosis": dict(low=10, high=12, unit="mg/kg", interval="PO cada 8–12 h", kind="mass", issue="acidosis", raas=False, source="Consenso iCatCare 2026: bicarbonato sódico 10–12 mg/kg q8–12h para mantener HCO₃⁻ >16 mmol/L.", evidence="Recomendación de consenso; no se asigna grado formal de certeza.", url="https://journals.sagepub.com/doi/10.1177/1098612X261466553", monitor="HCO₃⁻/CO₂ total, sodio, potasio y estado ácido-base."),
                "Darbepoetina · anemia renal": dict(low=.75, high=1, unit="µg/kg", interval="SC cada 7 días durante inducción; espaciar según PCV bajo control veterinario", kind="mass", issue="anemia", raas=False, source="Consenso iCatCare 2026: dosis inicial felina 0,75–1 µg/kg semanal hasta PCV alrededor de 30%; IRIS 2026 define umbrales de intervención más bajos.", evidence="Consenso; respaldado por estudios clínicos de cohorte y práctica clínica, con riesgo de hipertensión y anticuerpos anti-EPO.", url="https://journals.sagepub.com/doi/10.1177/1098612X261466553", monitor="PA y PCV antes de cada dosis en inducción; hierro; luego cada 1–3 meses al estabilizar."),
            }
        else:
            options = {
                "Telmisartán · proteinuria": dict(low=1, high=1, unit="mg/kg", interval="PO cada 24 h", kind="mass", issue="proteinuria", raas=True, source="Brown et al., 2020, doble ciego aleatorizado: 39 perros con ERC/proteinuria; umbral UPC >0,5 si azotémico o ≥1,0 si no azotémico.", evidence="Ensayo clínico aleatorizado; 20 telmisartán vs 19 enalapril, 120 días. La combinación produjo azotemia clínicamente relevante en 4/13; no combinar automáticamente.", url="https://pmc.ncbi.nlm.nih.gov/articles/PMC7694823/", monitor="Creatinina, potasio, PA e hidratación a 1–2 semanas; UPC a 4 semanas y luego según respuesta."),
                "Enalapril · proteinuria": dict(low=.5, high=.5, unit="mg/kg", interval="PO cada 12 h", kind="mass", issue="proteinuria", raas=True, source="Brown et al., 2020, ensayo clínico canino de proteinuria renal persistente; enalapril fue el comparador activo.", evidence="Ensayo clínico aleatorizado de un centro (n=39 total); no usar combinación ACEI+ARB como si fuese segura: empeoramiento de azotemia en 4/13 perros combinados.", url="https://pmc.ncbi.nlm.nih.gov/articles/PMC7694823/", monitor="Creatinina, potasio, PA e hidratación a 1–2 semanas; UPC a 4 semanas."),
                "Telmisartán · hipertensión": dict(low=1, high=1, unit="mg/kg", interval="PO cada 24 h", kind="mass", issue="hipertensión", raas=True, source="Consenso ACVIM 2018: dosis de referencia en hipertensión canina.", evidence="Consenso con evidencia clínica veterinaria limitada; individualizar por proteinuria, PA, hidratación y respuesta.", url="https://pubmed.ncbi.nlm.nih.gov/30353952/", monitor="PA, creatinina, potasio e hidratación 1–2 semanas tras inicio/ajuste."),
                "Hidralazina · hipertensión marcada": dict(low=.5, high=2, unit="mg/kg", interval="PO cada 12 h; valorar dosis baja y titular", kind="mass", issue="hypertension_oral", raas=False, source="Consenso ACVIM 2018, opción oral para aumento marcado de presión sin daño agudo de órgano diana.", evidence="Recomendación de consenso; el manejo de hipertensión aguda se apoya en experiencia clínica y requiere reevaluación frecuente.", url="https://pmc.ncbi.nlm.nih.gov/articles/PMC6271319/", monitor="PA y perfusión frecuentes al inicio; vigilar taquicardia, hipotensión y función renal."),
                "Maropitant inyectable · vómito activo": dict(low=1, high=1, unit="mg/kg", interval="SC/IV cada 24 h; hasta 5 días", kind="mass", issue="vomiting", raas=False, source="Ficha técnica española Cerenia solución inyectable: 1 mg/kg SC/IV q24h hasta 5 días.", evidence="Dosis autorizada para vómito canino; no es un ensayo de tratamiento específico de uremia/ERC.", url="https://www.zoetis.es/_locale-assets/spc/cerenia-inyectable.pdf", monitor="Vómitos, hidratación, ingesta y causa subyacente; revisar interacción con bloqueadores de canales de calcio."),
                "Maropitant comprimidos · vómito": dict(low=2, high=2, unit="mg/kg", interval="PO cada 24 h; hasta 14 días", kind="mass", issue="vomiting", raas=False, source="Ficha técnica española Cerenia comprimidos: 2 mg/kg PO q24h para vómito canino.", evidence="Dosis autorizada para vómito canino; no es un ensayo de tratamiento específico de uremia/ERC.", url="https://www.zoetis.es/_locale-assets/spc/cerenia-comprimidos.pdf", monitor="Vómitos, hidratación, ingesta y causa subyacente; revisar interacción con bloqueadores de canales de calcio."),
                "Darbepoetina · anemia renal": dict(low=.45, high=1, unit="µg/kg", interval="SC cada 7 días durante inducción; espaciar tras respuesta", kind="mass", issue="anemia", raas=False, source="IRIS CKD anemia review: 0,45–1 µg/kg SC semanal; cohorte retrospectiva de 33 perros, 85% alcanzó PCV ≥30%.", evidence="Estudio observacional retrospectivo, no ensayo aleatorizado. IRIS informa hipertensión en 24/25 perros de la cohorte que requirieron tratamiento; revisar autorización local.", url="https://www.iris-kidney.com/treatment-of-anemia-in-cats-with-ckd", monitor="PA y HCT/PCV antes de cada dosis en inducción; hierro; vigilar hipertensión, hiperpotasemia y signos neurológicos."),
                "Amlodipino · hipertensión grave": dict(low=.1, high=.5, unit="mg/kg", interval="PO cada 24 h; solo como parte del plan de hipertensión grave", kind="mass", issue="hypertension_severe", raas=False, source="Consenso ACVIM 2018: en perros con SBP >200 mmHg puede iniciarse RAAS-inhibidor más bloqueador de canal de calcio; intervalo de dosis citado 0,1–0,5 mg/kg q24h.", evidence="Consenso ACVIM; evidencia en hipertensión canina limitada y decisiones individualizadas.", url="https://pubmed.ncbi.nlm.nih.gov/30353952/", monitor="PA seriada estrecha y revisión de perfusión, hidratación y creatinina."),
            }

        active_indications = set()
        if proteinuric:
            active_indications.add("proteinuria")
        if hypertensive:
            active_indications.add("hipertensión")
        if species == "Canino" and sbp > 200 and (bp_confirmed or tod):
            active_indications.add("hypertension_severe")
        if sbp >= 180 and bp_confirmed and not tod:
            active_indications.add("hypertension_oral")
        if species == "Canino" and vomiting_active and not calcium_blocker:
            active_indications.add("vomiting")
        if species == "Felino" and (nausea or vomiting_active or appetite or weight_loss):
            active_indications.add("gastro")
        if species == "Felino" and low_k_confirmed:
            active_indications.add("potassium")
        if species == "Felino" and bicarbonate > 0 and bicarbonate < 16:
            active_indications.add("acidosis")
        if anemia_threshold and not anemia_symptomatic:
            active_indications.add("anemia")
        patient_options = {
            name: regimen for name, regimen in options.items()
            if regimen["issue"] in active_indications
            and not (regimen["raas"] and raas_hazard)
            and not (regimen["issue"] == "hypertension_severe" and raas_hazard)
            and not (regimen["issue"] in {"hipertensión", "hypertension_severe"} and hypotension)
            and not (regimen["issue"] in {"hipertensión", "hypertension_severe", "hypertension_oral"} and hypertension_risks)
            and not (name.startswith("Maropitant") and calcium_blocker)
        }
        if mode != "ERC estable" or not stable_hydrated or dehydration_present:
            patient_options = {name: regimen for name, regimen in patient_options.items() if regimen["issue"] == "vomiting"}
        elif not ckd_confirmed:
            patient_options = {name: regimen for name, regimen in patient_options.items() if regimen["issue"] in {"hipertensión", "hypertension_oral", "vomiting"}}

        if not patient_options:
            st.info("La calculadora no habilita una pauta con los datos/alertas actuales. El plan superior muestra las referencias de dosis aplazadas y el motivo; al resolver o reevaluar esos riesgos se podrá volver a valorar el cálculo.")
        else:
            selected = st.selectbox("Opción farmacológica para un problema detectado", list(patient_options))
            regimen = patient_options[selected]
            calculate_reference = st.checkbox(
                "Mostrar el cálculo aritmético de la pauta de referencia seleccionada",
                value=True,
                help="Se muestra automáticamente para los problemas detectados. Es una referencia publicada y no inicia ni prescribe un tratamiento; valida fármaco, producto, dosis y situación clínica antes de usarla.",
            )
            if species == "Canino" and selected.startswith("Amlodipino"):
                raas_plan_confirmed = st.checkbox("El plan clínico ya contempla el bloqueador RAAS concomitante para hipertensión canina grave")
            else:
                raas_plan_confirmed = True
            formulation = st.number_input("Concentración (mg/mL o µg/mL según unidad; 0 si no aplica)", min_value=0.0, value=0.0, step=0.1, format="%.3f")
            mEq_conc = st.number_input("Concentración de potasio (mEq/mL; 0 si no aplica)", min_value=0.0, value=0.0, step=0.1, format="%.2f")
            if regimen["issue"] == "proteinuria":
                eligible = proteinuric
            elif regimen["issue"] == "hipertensión":
                eligible = hypertensive
            elif regimen["issue"] == "hypertension_severe":
                eligible = sbp > 200 and (bp_confirmed or tod) and raas_plan_confirmed
            elif regimen["issue"] == "hypertension_oral":
                eligible = sbp >= 180 and bp_confirmed and not tod
            elif regimen["issue"] == "gastro":
                eligible = nausea or vomiting_active or appetite or weight_loss
            elif regimen["issue"] == "potassium":
                eligible = low_k_confirmed and species == "Felino"
            elif regimen["issue"] == "acidosis":
                eligible = species == "Felino" and bicarbonate > 0 and bicarbonate < 16
            elif regimen["issue"] == "vomiting":
                eligible = species == "Canino" and vomiting_active and not calcium_blocker
            else:
                eligible = anemia_threshold and hct > 0
            block_reasons = []
            if mode != "ERC estable" and regimen["issue"] != "vomiting":
                block_reasons.append("el contexto es LRA/agudización, no ERC estable")
            if not ckd_confirmed and regimen["issue"] not in {"hipertensión", "hypertension_severe", "hypertension_oral", "vomiting"}:
                block_reasons.append("la ERC no está confirmada")
            if not stable_hydrated and not dehydration_present and regimen["issue"] != "vomiting":
                block_reasons.append("no se confirmó estabilidad e hidratación adecuadas")
            if dehydration_present and regimen["issue"] != "vomiting":
                block_reasons.append("hay deshidratación/hipovolemia marcada")
            if regimen["raas"] and high_k_confirmed:
                block_reasons.append("hay hiperpotasemia, por lo que se bloquea el inhibidor RAAS")
            if regimen["raas"] and hypotension:
                block_reasons.append("hay hipotensión/perfusión inadecuada")
            if regimen["raas"] and nephrotoxins:
                block_reasons.append("se registró exposición nefrotóxica")
            if regimen["issue"] in {"hipertensión", "hypertension_severe", "hypertension_oral"} and hypotension:
                block_reasons.append("la hipotensión contraindica calcular esta pauta antihipertensiva")
            if regimen["issue"] in {"hipertensión", "hypertension_severe", "hypertension_oral"} and (oliguria_signal or volume_overload or high_k_confirmed):
                block_reasons.append("hay oliguria/sobrecarga o hiperpotasemia; primero se debe estabilizar y reevaluar la presión")
            if selected.startswith("Citrato") and high_k_confirmed:
                block_reasons.append("hay hiperpotasemia; se bloquea el citrato potásico")
            if selected.startswith("Citrato") and potassium <= 0:
                block_reasons.append("falta un valor de potasio para comprobar seguridad")
            if regimen["issue"] == "potassium" and (not low_k_confirmed or potassium <= 0):
                block_reasons.append("no se confirmó potasio bajo con resultado disponible")
            if regimen["issue"] == "anemia" and anemia_symptomatic:
                block_reasons.append("hay anemia sintomática que requiere estabilización")
            blocked = bool(block_reasons)
            if not calculate_reference:
                st.info("Selecciona la pauta adecuada y confirma que quieres ver el cálculo aritmético; la aplicación no propone ni inicia el tratamiento automáticamente.")
            elif not eligible:
                st.warning("No se cumplen los datos de elegibilidad registrados para esta indicación; no se calcula una dosis.")
            elif blocked:
                st.error("No se calcula esta pauta porque " + "; ".join(block_reasons) + ". Resolver/revaluar y repetir los datos antes de reconsiderarla.")
            else:
                st.markdown(f"**Fuente/tipo:** {regimen['source']}  \n**Evidencia:** {regimen['evidence']}  \n**Monitorización:** {regimen['monitor']}")
                regimen_interval = regimen["interval"]
                if species == "Felino" and selected.startswith("Mirtazapina"):
                    regimen_interval = "PO o transdérmica cada 48 h como referencia por ERC avanzada" if final_stage >= 3 else "PO o transdérmica cada 24 h como referencia inicial"
                st.markdown(f"**Vía/intervalo publicado:** {regimen_interval}")
                if regimen["kind"] == "fixed":
                    quantity_low, quantity_high = regimen["low"], regimen["high"]
                    amount = f"{quantity_low:g} {regimen['unit']} por toma" if quantity_low == quantity_high else f"{quantity_low:g}–{quantity_high:g} {regimen['unit']} por toma"
                    if mEq_conc > 0 and regimen["unit"] == "mEq/gato":
                        amount += f" · volumen aritmético {quantity_low/mEq_conc:.3g}–{quantity_high/mEq_conc:.3g} mL"
                    elif formulation > 0 and regimen["unit"] == "mg/gato":
                        amount += f" · volumen aritmético {quantity_low/formulation:.3g} mL"
                else:
                    quantity_low = weight * regimen["low"]
                    quantity_high = weight * regimen["high"]
                    amount = f"{quantity_low:.3g}–{quantity_high:.3g} {regimen['unit'].split('/')[0]} por toma"
                    if formulation > 0:
                        amount += f" · volumen aritmético {quantity_low/formulation:.3g}–{quantity_high/formulation:.3g} mL"
                st.metric("Cantidad calculada", amount)
                st.info("Resultado matemático sin redondeo. En mirtazapina se calcula por gato; en citrato potásico para hipopotasemia, en mEq/gato. No equivale a una dosis prescrita.")
                st.caption(f"Fuente: [{regimen['url']}]({regimen['url']})")

        with st.expander("Calculadora aritmética de una pauta ya prescrita"):
            st.caption("Úsala solo para transcribir una orden veterinaria confirmada. No selecciona fármaco, dosis ni frecuencia.")
            prescribed = st.number_input("Dosis prescrita (valor numérico)", min_value=0.0, value=0.0, step=0.1, key="custom_dose")
            prescribed_unit = st.selectbox("Unidad de la dosis", ["mg/kg por toma", "µg/kg por toma", "mEq/kg por toma", "mg por gato/toma", "mEq por gato/toma"])
            prescribed_route = st.text_input("Vía indicada en la orden", placeholder="p. ej., PO, SC")
            prescribed_interval = st.text_input("Intervalo indicado en la orden", placeholder="p. ej., cada 12 h")
            product_conc = st.number_input("Concentración del producto (misma unidad base por mL; 0 si no es líquido)", min_value=0.0, value=0.0, step=0.1, key="custom_conc")
            if prescribed > 0:
                per_dose = prescribed * weight if "/kg" in prescribed_unit else prescribed
                base_unit = prescribed_unit.split(" ")[0]
                st.write(f"Cantidad por toma: **{per_dose:.4g} {base_unit}** · Vía: **{prescribed_route or 'no indicada'}** · Intervalo: **{prescribed_interval or 'no indicado'}**")
                if product_conc > 0:
                    st.write(f"Volumen aritmético: **{per_dose/product_conc:.4g} mL por toma**")

    with t_evidence:
        st.subheader("Evidencia científica y fuentes")
        st.write("La app describe diseño, población y limitaciones disponibles. No convierte tipos de publicación en grados de certeza ni inventa porcentajes de acuerdo.")
        sources = [
            ("IRIS Guidelines 2026", "Guía de consenso actualizada: clasificación/ tratamiento ERC perros y gatos, gradación LRA y nuevos umbrales de anemia. La guía advierte que algunas dosis son empíricas y requieren valoración riesgo-beneficio.", "https://www.iris-kidney.com/iris-guidelines-1"),
            ("IRIS best practice consensus on AKI (2024), resumen 2026", "Consenso de mejores prácticas para perros y gatos, publicado en The Veterinary Journal 305 (2024), 106068; revisión de diagnóstico, fluidos, electrolitos, nefrotóxicos y seguimiento. IRIS señala que parte de las recomendaciones se basa en consenso experto y que el grado no predice por sí solo reversibilidad.", "https://doi.org/10.1016/j.tvjl.2024.106068"),
            ("iCatCare feline CKD consensus 2026", "Consenso clínico para gatos con ERC; revisa estudios primarios por complicación e incluye dosis y monitorización. No usa una escala GRADE explícita en las recomendaciones consultadas.", "https://journals.sagepub.com/doi/10.1177/1098612X261466553"),
            ("ACVIM systemic hypertension consensus 2018", "Consenso para perros y gatos; incluye método de medición, categorías de riesgo y tratamiento individualizado por especie/comorbilidad.", "https://pubmed.ncbi.nlm.nih.gov/30353952/"),
            ("Cerenia — ficha técnica española de maropitant", "Ficha regulatoria del producto: vómito en perros, 1 mg/kg SC/IV q24h hasta 5 días; comprimidos 2 mg/kg PO q24h según ficha. Interacción indicada con antagonistas de canales de calcio. Dosis autorizada para vómito, no específicamente validada para uremia/ERC.", "https://www.zoetis.es/_locale-assets/spc/cerenia-inyectable.pdf"),
            ("Cerenia comprimidos — ficha técnica española", "Comprimidos para perros: maropitant 2 mg/kg PO cada 24 h para tratamiento/prevención del vómito; consultar peso y redondeo de comprimidos en la tabla del producto.", "https://www.zoetis.es/_locale-assets/spc/cerenia-comprimidos.pdf"),
            ("Brown et al., 2020 — telmisartan vs enalapril in dogs", "Ensayo clínico prospectivo, aleatorizado y doble ciego, un centro, 39 perros con ERC/proteinuria, seguimiento 120 días. No es evidencia universal: muestra pequeña; azotemia relevante con combinación en 4/13.", "https://pmc.ncbi.nlm.nih.gov/articles/PMC7694823/"),
            ("Chalhoub et al., 2012 — darbepoetin in cats", "Serie retrospectiva de 25 gatos de 66 tratados, anemia por ERC; 14/25 alcanzaron PCV ≥25% al día 56. Selección por disponibilidad de seguimiento y posibilidad de sesgo; efectos adversos incluyeron hipertensión.", "https://onlinelibrary.wiley.com/doi/10.1111/j.1939-1676.2011.00864.x"),
            ("Fiocchi et al., 2017 — darbepoetin in dogs", "Estudio multicéntrico retrospectivo de 33 perros con ERC; 28/33 alcanzaron PCV ≥30%. No aleatorizado; se notificaron eventos adversos y no equivale a una prescripción segura para todo paciente.", "https://pubmed.ncbi.nlm.nih.gov/28256075/"),
            ("IRIS CKD staging system", "Guía para perros y gatos: diagnosticar antes de estadificar, paciente estable/hidratado, interpretación de creatinina/SDMA, UPC y PA; discordancias requieren contexto y repetición.", "https://www.iris-kidney.com/iris-staging-system"),
        ]
        for title, note, url in sources:
            with st.container(border=True):
                st.markdown(f"**[{title}]({url})**")
                st.write(note)
        st.info("La certeza o el nivel de evidencia se indica solo cuando la fuente lo evalúa explícitamente. ‘Consenso’, ‘ensayo clínico’ y ‘estudio observacional’ son diseños/tipos de evidencia, no equivalen por sí solos a una calificación GRADE.")
    with t_followup:
        st.subheader("Seguimiento y reevaluación")
        if issues:
            for issue in issues:
                st.markdown(f"- **{issue['title']}:** {issue['monitoring']} [Fuente]({issue['source']})")
        st.markdown("#### Objetivos y criterios de respuesta")
        st.markdown("- Proteinuria: documentar tendencia descendente de UPC con creatinina estable; aumento de creatinina/UPC obliga a reevaluar causa y tolerancia.")
        st.markdown("- Hipertensión: reducir riesgo de daño de órgano diana, evitando hipotensión; registrar varias lecturas y técnica.")
        st.markdown("- Fósforo: objetivo depende de especie/estadio y guía vigente; repetir tras cambio dietario/quelante, no ajustar a ciegas.")
        st.markdown("- Anemia: confirmar persistencia y causas corregibles; monitorizar hematocrito, presión, hierro y respuesta antes de cambiar frecuencia.")
        st.markdown("- LRA: primer control pocos días tras alta; IRIS aconseja vigilancia de función renal al menos cada 3 meses durante el primer año tras LRA, ajustada a evolución.")
        st.markdown("#### Criterios de escalada")
        if aki_grade in {"II", "III", "IV", "V"} or oliguria_signal or volume_overload or obstruction or high_k_confirmed or anemia_symptomatic or sbp > 200 or tod:
            st.error("Derivación/hospitalización prioritaria: LRA azotémica, oliguria/anuria, sobrecarga, obstrucción, hiperpotasemia confirmada o hipertensión con daño de órgano diana/grave.")
        elif sbp >= 180:
            st.warning("PA sistólica ≥180 mmHg: confirmación y valoración clínica prioritaria; la hospitalización depende de daño de órgano diana, cifras, estabilidad y contexto.")
        else:
            st.write("Escalar si empeora creatinina/SDMA, UPC, PA, potasio, acidosis, fósforo, hematocrito, ingesta, peso o signos clínicos; valorar nefrología si no se controlan complicaciones.")

    st.divider()
    st.caption("Alcance actual: cubre clasificación, alertas de complicaciones y varios regímenes con dosis publicadas. Cuando faltan datos, la evidencia es débil o el régimen no está suficientemente respaldado para la especie, la aplicación lo señala y no calcula una dosis. Debe validarse clínicamente antes de uso asistencial.")
st.markdown('<div id="hematologia-coagulacion"></div>', unsafe_allow_html=True)
with st.expander("Hematología y coagulación", expanded=False):
    # Calculadoras hematológicas y de coagulación integradas
    st.divider()
    st.header("🩸 Hematología y coagulación — perros y gatos")
    st.caption(
        "Cálculos orientativos a partir de resultados del laboratorio. Interpreta cada parámetro "
        "con los intervalos del analizador/laboratorio que procesó la muestra."
    )

    hemo_tab, hemocalc_tab, pt_tab = st.tabs(
        ["Interpretación de anemia", "Hemocalculadora transfusional", "Coagulación — IDEXX Coag Dx"]
    )

    with hemo_tab:
        st.subheader("¿Hay anemia? ¿Es regenerativa? ¿Qué causas considerar?")
        st.caption(
            "La interpretación empieza comparando el hematocrito con el intervalo del laboratorio y valorando el recuento absoluto de reticulocitos. "
            "La salida organiza patrones y diferenciales para orientar la revisión clínica; no identifica por sí sola la causa."
        )
        ha, hb, hc = st.columns(3)
        with ha:
            hct_now = st.number_input("Hematocrito actual (%)", min_value=0.0, max_value=100.0, value=0.0, step=0.1, key="interp_hct")
        with hb:
            default_hct_low = 41.0 if species == "Canino" else 31.0
            hct_low = st.number_input(
                "Límite inferior del laboratorio (%)", min_value=0.0, max_value=100.0,
                value=default_hct_low, step=0.5, key="interp_hct_low",
                help="El valor inicial es solo un ejemplo de Cornell Advia. Sustitúyelo por el intervalo del analizador que procesó la muestra."
            )
        with hc:
            anemia_duration = st.selectbox(
                "Tiempo desde el inicio probable de la anemia",
                ["No se sabe", "0–2 días", "3–5 días", "Más de 5 días"], key="interp_anemia_duration"
            )

        retic_method = st.radio(
            "Dato de reticulocitos disponible",
            ["Recuento absoluto del analizador", "Porcentaje y RBC para calcularlo"],
            horizontal=True, key="interp_retic_method"
        )
        if retic_method == "Recuento absoluto del analizador":
            abs_retic_input = st.number_input(
                "Reticulocitos absolutos (/µL; en gatos, agregados)", min_value=0.0, value=0.0,
                step=1000.0, key="interp_abs_retic"
            )
            abs_retic = abs_retic_input
        else:
            retic_pct_input = st.number_input("Reticulocitos (%)", min_value=0.0, value=0.0, step=0.1, key="interp_retic_pct")
            retic_rbc_input = st.number_input("RBC (×10⁶/µL)", min_value=0.0, value=0.0, step=0.1, key="interp_retic_rbc")
            abs_retic = retic_pct_input / 100 * retic_rbc_input * 1_000_000
            if retic_pct_input > 0 and retic_rbc_input > 0:
                st.caption(f"Recuento absoluto calculado: {abs_retic:,.0f} /µL".replace(",", "."))

        with st.expander("Añadir índices del analizador y hallazgos del frotis (opcionales)"):
            st.caption("Usa los intervalos impresos por el laboratorio. Los índices apoyan la clasificación morfológica, pero no sustituyen reticulocitos ni frotis.")
            im1, im2, im3, im4, im5, im6 = st.columns(6)
            with im1:
                mcv_val = st.number_input("VCM", min_value=0.0, value=0.0, step=0.1, key="interp_mcv")
            with im2:
                mcv_low = st.number_input("VCM mín.", min_value=0.0, value=0.0, step=0.1, key="interp_mcv_low")
            with im3:
                mcv_high = st.number_input("VCM máx.", min_value=0.0, value=0.0, step=0.1, key="interp_mcv_high")
            with im4:
                mchc_val = st.number_input("CHCM", min_value=0.0, value=0.0, step=0.1, key="interp_mchc")
            with im5:
                mchc_low = st.number_input("CHCM mín.", min_value=0.0, value=0.0, step=0.1, key="interp_mchc_low")
            with im6:
                mchc_high = st.number_input("CHCM máx.", min_value=0.0, value=0.0, step=0.1, key="interp_mchc_high")
            smear_polychromasia = st.selectbox("Policromasia en frotis", ["No informada", "Ausente", "Presente"], key="interp_polychromasia")
            smear_agglutination = st.checkbox("Aglutinación o esferocitos descritos", key="interp_agglutination")
            smear_oxidative = st.checkbox("Cuerpos de Heinz, eccentrocitos o parásitos eritrocitarios", key="interp_oxidative")

        anemia_clues = st.multiselect(
            "Datos clínicos que están presentes (opcionales)",
            [
                "Hemorragia evidente o sospechada",
                "Ictericia, bilirrubina alta o hemoglobinemia/hemoglobinuria",
                "Enfermedad renal crónica/azotemia",
                "Inflamación, infección o neoplasia conocidas",
                "FeLV/FIV positivo o estado desconocido (gato)",
                "Otras citopenias o células anormales en frotis",
                "Microcitosis/hipocromía, hierro bajo o pérdida crónica posible",
                "Exposición a fármacos o tóxicos relevante",
            ], key="interp_anemia_clues"
        )

        anemia_present = hct_now > 0 and hct_now < hct_low
        if hct_now <= 0:
            st.info("Introduce el hematocrito actual y el límite inferior del laboratorio para iniciar la clasificación.")
        elif not anemia_present:
            st.success(f"Con estos datos no hay anemia según el hematocrito: {hct_now:.1f}% no está por debajo del límite inferior indicado ({hct_low:.1f}%).")
            st.caption("Esto no descarta cambios respecto al valor basal, anemia enmascarada por deshidratación ni alteraciones de otras líneas celulares.")
        elif abs_retic <= 0:
            st.warning("Hay anemia, pero falta un recuento de reticulocitos válido: no se puede clasificar la respuesta medular.")
        else:
            retic_threshold = 60_000 if species == "Canino" else 50_000
            if abs_retic > retic_threshold:
                regeneration_status = "regenerativa"
                st.success(f"Anemia regenerativa: {abs_retic:,.0f} reticulocitos/µL supera el umbral orientativo de {retic_threshold:,.0f}/µL para {species.lower()}.".replace(",", "."))
                st.write("**Mecanismos principales a investigar:** pérdida de sangre o destrucción de eritrocitos (hemólisis).")
            elif anemia_duration == "0–2 días":
                regeneration_status = "respuesta aún no concluyente"
                st.warning("El recuento aún no muestra regeneración, pero la anemia puede ser demasiado reciente: la respuesta medular suele tardar varios días. No la clasifiques todavía como no regenerativa.")
                st.write("**Siguiente paso orientativo:** revisar frotis y evolución; repetir hematocrito/reticulocitos en 3–5 días si el veterinario lo considera clínicamente apropiado.")
            elif anemia_duration == "3–5 días":
                regeneration_status = "respuesta limítrofe / pendiente de reevaluación"
                st.warning("La respuesta puede estar empezando. Un recuento bajo en esta ventana no confirma por sí solo anemia no regenerativa; integra frotis, cronología y controles seriados.")
            elif anemia_duration == "No se sabe":
                regeneration_status = "respuesta insuficiente o indeterminada por cronología"
                st.warning("El recuento está bajo, pero sin conocer la duración no se distingue con seguridad una anemia no regenerativa de una fase pre-regenerativa.")
            else:
                regeneration_status = "no regenerativa o respuesta inadecuada"
                st.warning("Anemia no regenerativa/inadecuadamente regenerativa según el recuento actual y una duración mayor de 5 días; confirma el recuento, frotis y tendencias antes de concluir.")
                st.write("**Mecanismo principal a investigar:** producción eritroide insuficiente o ineficaz; también puede coexistir pérdida o hemólisis.")

            dog_severity = ("leve" if hct_now >= 30 else "moderada" if hct_now >= 20 else "grave")
            cat_severity = ("leve" if hct_now >= 25 else "moderada" if hct_now >= 15 else "grave")
            severity = dog_severity if species == "Canino" else cat_severity
            st.write(f"**Gravedad orientativa por Hto:** {severity} ({hct_now:.1f}%). Los cortes son aproximados y no deciden por sí solos transfusión ni urgencia.")

            morphology = []
            if mcv_val > 0 and mcv_low > 0 and mcv_high > mcv_low:
                morphology.append("VCM " + ("bajo (microcítico)" if mcv_val < mcv_low else "alto (macrocítico)" if mcv_val > mcv_high else "en intervalo (normocítico)"))
            if mchc_val > 0 and mchc_low > 0 and mchc_high > mchc_low:
                morphology.append("CHCM " + ("baja (hipocrómica)" if mchc_val < mchc_low else "alta: comprobar interferencias/artefactos" if mchc_val > mchc_high else "en intervalo (normocrómica)"))
            if morphology:
                st.write("**Patrón morfológico del analizador:** " + "; ".join(morphology) + ".")
                if any("microcítico" in item for item in morphology) and any("hipocrómica" in item for item in morphology):
                    st.write("La microcitosis/hipocromía puede apoyar ferropenia o pérdida crónica, pero no es diagnóstica; valorar hierro y buscar pérdidas, especialmente digestivas o parasitarias.")
                if any("macrocítico" in item for item in morphology) and any("regenerativa" in item for item in morphology):
                    st.caption("La macrocitosis puede acompañar regeneración, pero los índices normales no la descartan y la macrocitosis no la demuestra por sí sola.")
            if smear_polychromasia == "Presente":
                st.caption("La policromasia apoya liberación de eritrocitos inmaduros, pero debe concordar con reticulocitos y contexto.")

            likely_causes = []
            if regeneration_status == "regenerativa":
                if "Hemorragia evidente o sospechada" in anemia_clues:
                    likely_causes.append("pérdida sanguínea (externa, cavitaria o gastrointestinal; valorar pérdida crónica y hierro si procede)")
                if ("Ictericia, bilirrubina alta o hemoglobinemia/hemoglobinuria" in anemia_clues or smear_agglutination or smear_oxidative):
                    likely_causes.append("hemólisis (inmunomediada, oxidativa/tóxica, infecciosa o microangiopática según frotis y pruebas)")
                if not likely_causes:
                    likely_causes.append("hemorragia o hemólisis; hacen falta historia, exploración, frotis y pruebas dirigidas para priorizarlas")
            elif regeneration_status == "no regenerativa o respuesta inadecuada":
                likely_causes.extend([
                    "inflamación/infección/neoplasia o enfermedad renal crónica con menor estímulo eritropoyético",
                    "supresión, infiltración o enfermedad primaria de médula ósea; valorar si también hay leucopenia/trombocitopenia o células anormales",
                ])
                if species == "Felino":
                    likely_causes.append("FeLV/FIV y otras causas infecciosas felinas; confirmar estado si no se conoce")
                if any("microcítico" in item for item in morphology) or "Microcitosis/hipocromía, hierro bajo o pérdida crónica posible" in anemia_clues:
                    likely_causes.append("ferropenia por pérdida crónica, además de otras causas de microcitosis")
                if "Exposición a fármacos o tóxicos relevante" in anemia_clues:
                    likely_causes.append("efecto farmacológico/tóxico sobre eritrocitos o médula ósea")
            elif regeneration_status in {"respuesta aún no concluyente", "respuesta limítrofe / pendiente de reevaluación", "respuesta insuficiente o indeterminada por cronología"}:
                likely_causes.append("si se confirma regeneración: hemorragia o hemólisis; si persiste una respuesta baja: enfermedad inflamatoria/renal, FeLV/FIV en gatos o alteración medular, entre otras")
            if likely_causes:
                st.markdown("**Posibles causas a priorizar, no diagnósticos:**\n" + "\n".join(f"- {cause}" for cause in dict.fromkeys(likely_causes)))

            with st.expander("Qué suele ayudar a diferenciar las causas"):
                st.markdown(
                    "- **Sangrado:** historia y exploración, proteínas totales, evaluación de abdomen/tórax, heces/orina y pruebas de coagulación según sospecha.\n"
                    "- **Hemólisis:** frotis manual, bilirrubina, plasma/orina, autoaglutinación y pruebas de antiglobulina cuando estén indicadas; buscar oxidantes e infecciones según especie/zona.\n"
                    "- **No regenerativa:** bioquímica y urianálisis (incluida función renal), inflamación/infección, FeLV/FIV en gatos, revisión de medicación y otras líneas celulares; valorar médula ósea si está indicado.\n"
                    "- **Microcitosis/hipocromía:** estudiar hierro y localizar pérdidas crónicas; no diagnosticar ferropenia solo por VCM/CHCM."
                )
        with st.expander("Fuentes y límites de la interpretación"):
            st.markdown(
                "- [eClinPath/Cornell — Anemia](https://eclinpath.com/hematology/anemia/): clasifica por gravedad, índices y respuesta regenerativa; advierte que VCM/CHCM no sustituyen el recuento de reticulocitos.\n"
                "- [eClinPath/Cornell — Evaluación de regeneración](https://eclinpath.com/hematology/anemia/assessment-regeneration/): uso de reticulocitos absolutos por especie y retraso de varios días tras el inicio.\n"
                "- [ACVIM — Feline non-regenerative anemia: diagnostic and treatment recommendations](https://pmc.ncbi.nlm.nih.gov/articles/PMC10814193/): interpretación de reticulocitos agregados en gatos y diferenciales de anemia no regenerativa.\n"
                "- [eClinPath/Cornell — Causas de anemia](https://eclinpath.com/hematology/anemia/causes-of-anemia/): mecanismos y causas diferenciales."
            )
        st.caption("La regeneración indica respuesta medular, no la causa de la anemia. Una muestra, un índice o un umbral aislados pueden inducir a error; confirmar con el laboratorio veterinario y el cuadro clínico.")

    with hemocalc_tab:
        st.subheader("Hemocalculadora transfusional")
        st.caption(
            "Selecciona la especie en el panel lateral, el producto y los datos de la unidad. "
            "La herramienta estima el volumen y después convierte una velocidad elegida en mL/h y gotas/min."
        )
        tx_component = st.selectbox(
            "Hemoderivado",
            ["Concentrado de eritrocitos", "Sangre total", "Plasma", "Concentrado de plaquetas", "Crioprecipitado"],
            key="tx_component_unified",
        )
        tx_weight = st.number_input("Peso del receptor (kg)", min_value=0.01, value=float(weight), step=0.1, key="tx_weight_unified")
        tx_volume_ml = 0.0

        if tx_component in {"Concentrado de eritrocitos", "Sangre total"}:
            st.markdown("#### Volumen de eritrocitos / sangre total")
            st.caption("Usa el hematocrito medido del producto. Fórmula: peso × volumen sanguíneo estimado × (Hto objetivo − Hto actual) / Hto del producto.")
            t1, t2, t3 = st.columns(3)
            with t1:
                tx_hct_now = st.number_input("Hto del receptor (%)", min_value=0.0, max_value=100.0, value=0.0, step=0.1, key="tx_hct_now_unified")
            with t2:
                tx_hct_goal = st.number_input("Hto objetivo (%)", min_value=0.0, max_value=100.0, value=0.0, step=0.1, key="tx_hct_goal_unified")
            with t3:
                default_product_hct = 60.0 if species == "Canino" else 45.0
                tx_hct_unit = st.number_input(
                    "Hto del producto (%)", min_value=0.1, max_value=100.0, value=default_product_hct,
                    step=1.0, key="tx_hct_unit_unified",
                    help="Los valores iniciales son solo orientativos. Sustitúyelos por el Hto real de la bolsa/unidad."
                )
            default_bv = 90.0 if species == "Canino" else 60.0
            tx_bv = st.number_input(
                "Volumen sanguíneo estimado (mL/kg)", min_value=1.0, max_value=150.0,
                value=default_bv, step=1.0, key="tx_bv_unified",
                help="Valor editable; las publicaciones difieren, especialmente en gatos."
            )
            if tx_hct_now > 0 and tx_hct_goal > tx_hct_now and tx_hct_unit > 0:
                tx_volume_ml = tx_weight * tx_bv * (tx_hct_goal - tx_hct_now) / tx_hct_unit
                st.metric("Volumen estimado", f"{tx_volume_ml:.1f} mL", f"{tx_volume_ml / tx_weight:.1f} mL/kg")
                st.info("La guía de BSAnimal da como regla aproximada que 10 mL/kg de concentrado de eritrocitos eleva el Hto alrededor de 5–8%; el objetivo debe ser el mínimo necesario según respuesta clínica.")
            elif tx_hct_now > 0 and tx_hct_goal <= tx_hct_now:
                st.warning("El Hto objetivo debe superar al actual para estimar un volumen de reposición eritrocitaria.")
            else:
                st.info("Introduce Hto actual y objetivo para estimar el volumen.")

        elif tx_component == "Plasma":
            st.markdown("#### Volumen de plasma")
            plasma_basis = st.selectbox(
                "Base de cálculo",
                ["Pauta orientativa BSAnimal: 10 mL/kg", "Caso grave con hipotensión refractaria (20–60 mL/kg)", "Otra pauta indicada por el veterinario"],
                key="tx_plasma_basis",
            )
            if plasma_basis.startswith("Pauta orientativa"):
                tx_plasma_dose = 10.0
                st.caption("La guía de BSAnimal describe 10 mL/kg; en casos refractarios puede repetirse según la respuesta y el protocolo.")
            elif plasma_basis.startswith("Caso grave"):
                tx_plasma_dose = st.number_input("Dosis seleccionada dentro del rango (mL/kg)", min_value=20.0, max_value=60.0, value=20.0, step=1.0, key="tx_plasma_severe_dose")
                st.warning("Selecciona esta opción solo si el veterinario responsable ha establecido esa indicación. No es una dosis automática para cualquier paciente con hipotensión.")
            else:
                tx_plasma_dose = st.number_input("Dosis prescrita (mL/kg)", min_value=0.1, max_value=100.0, value=10.0, step=0.5, key="tx_plasma_custom_dose")
            tx_volume_ml = tx_weight * tx_plasma_dose
            st.metric("Volumen de plasma calculado", f"{tx_volume_ml:.1f} mL", f"{tx_plasma_dose:.1f} mL/kg")
            st.caption("La dosis publicada varía entre protocolos y productos. El plasma no es una forma eficiente de corregir hipoalbuminemia y puede añadir una carga de volumen importante.")

        elif tx_component == "Concentrado de plaquetas":
            st.markdown("#### Volumen de concentrado de plaquetas")
            if species == "Canino":
                platelet_basis = st.selectbox(
                    "Dosis de referencia BSAnimal (caninos)",
                    ["40 mL/10 kg (extremo inferior)", "55 mL/10 kg (punto medio)", "70 mL/10 kg (extremo superior)", "Usar pauta del banco (mL/kg)"],
                    key="tx_platelet_basis",
                )
                if platelet_basis.startswith("40"):
                    tx_platelet_dose = 4.0
                elif platelet_basis.startswith("55"):
                    tx_platelet_dose = 5.5
                elif platelet_basis.startswith("70"):
                    tx_platelet_dose = 7.0
                else:
                    tx_platelet_dose = st.number_input("Dosis indicada (mL/kg)", min_value=0.1, max_value=30.0, value=4.0, step=0.5, key="tx_platelet_custom")
                st.caption("Referencia de BSAnimal: una unidad de concentrado de plaquetas de 40–70 mL por cada 10 kg; el aumento esperado es variable y puede no reflejarse bien en el contador automático.")
            else:
                st.warning("La pauta de concentrado de plaquetas citada aquí por BSAnimal es canina. Para gatos, usa únicamente la dosis y el producto indicados por el banco de sangre felino.")
                tx_platelet_dose = st.number_input("Dosis indicada por el banco (mL/kg)", min_value=0.0, max_value=30.0, value=0.0, step=0.5, key="tx_platelet_feline_dose")
            if tx_platelet_dose > 0:
                tx_volume_ml = tx_weight * tx_platelet_dose
                st.metric("Volumen calculado", f"{tx_volume_ml:.1f} mL", f"{tx_platelet_dose:.1f} mL/kg")

        else:
            st.markdown("#### Volumen de crioprecipitado")
            if species == "Canino":
                cryo_basis = st.selectbox("Dosis de referencia BSAnimal (caninos)", ["4 mL/kg", "4,5 mL/kg", "5 mL/kg", "Otra pauta indicada"], key="tx_cryo_basis")
                if cryo_basis == "4 mL/kg":
                    tx_cryo_dose = 4.0
                elif cryo_basis == "4,5 mL/kg":
                    tx_cryo_dose = 4.5
                elif cryo_basis == "5 mL/kg":
                    tx_cryo_dose = 5.0
                else:
                    tx_cryo_dose = st.number_input("Dosis indicada (mL/kg)", min_value=0.1, max_value=30.0, value=4.0, step=0.5, key="tx_cryo_custom")
                st.caption("BSAnimal describe 4–5 mL/kg para perros; el manual especifica que su crioprecipitado canino debe usarse solo en perros.")
                tx_volume_ml = tx_weight * tx_cryo_dose
                st.metric("Volumen calculado", f"{tx_volume_ml:.1f} mL", f"{tx_cryo_dose:.1f} mL/kg")
            else:
                st.warning("La referencia BSAnimal consultada es para crioprecipitado canino. No extrapoles esa pauta a gatos; introduce únicamente una dosis felina confirmada por el banco de sangre.")
                tx_cryo_dose = st.number_input("Dosis felina indicada (mL/kg)", min_value=0.0, max_value=30.0, value=0.0, step=0.5, key="tx_cryo_feline_dose")
                if tx_cryo_dose > 0:
                    tx_volume_ml = tx_weight * tx_cryo_dose
                    st.metric("Volumen calculado", f"{tx_volume_ml:.1f} mL", f"{tx_cryo_dose:.1f} mL/kg")

        if tx_volume_ml > 0:
            st.divider()
            st.markdown("#### Velocidad y gotas por gravedad")
            tx_rate_modes = ["Inicio de monitorización (primeros 15–30 min)", "Paciente normovolémico", "Riesgo de sobrecarga de volumen"]
            if tx_component in {"Concentrado de eritrocitos", "Sangre total"}:
                tx_rate_modes.append("Shock hipovolémico por hemorragia aguda (entorno intensivo)")
            tx_rate_mode = st.selectbox("Situación de administración", tx_rate_modes, key="tx_rate_mode")
            if tx_rate_mode.startswith("Inicio"):
                rate_low, rate_high, rate_default = 0.25, 0.5, 0.5
            elif tx_rate_mode == "Riesgo de sobrecarga de volumen":
                rate_low, rate_high, rate_default = 1.0, 3.0, 1.0
            elif tx_rate_mode.startswith("Shock"):
                rate_low, rate_high, rate_default = 20.0, 60.0, 20.0
                st.warning("La guía reserva estas velocidades para hemorragia aguda con shock y monitorización intensiva; puede requerirse ECG y control de calcio.")
            elif tx_component == "Crioprecipitado":
                rate_low, rate_high, rate_default = 2.0, 4.0, 3.0
            elif tx_component == "Concentrado de plaquetas" and species == "Canino":
                rate_low, rate_high, rate_default = 5.0, 5.0, 5.0
            elif species == "Canino":
                rate_low, rate_high, rate_default = 5.0, 10.0, 7.5
            else:
                rate_low, rate_high, rate_default = 3.0, 5.0, 4.0
            rate_columns = st.columns(3)
            with rate_columns[0]:
                if rate_low == rate_high:
                    tx_rate = rate_default
                    st.metric("Velocidad (mL/kg/h)", f"{tx_rate:.1f}")
                else:
                    tx_rate = st.number_input(
                        "Velocidad elegida (mL/kg/h)", min_value=rate_low, max_value=rate_high,
                        value=rate_default, step=0.1, key="tx_rate_value"
                    )
            with rate_columns[1]:
                tx_drop_factor = st.selectbox("Equipo", ["10 gotas/mL", "15 gotas/mL", "20 gotas/mL", "60 gotas/mL"], index=2, key="tx_drop_factor")
            with rate_columns[2]:
                drop_factor = int(tx_drop_factor.split()[0])
                tx_total_ml_hr = tx_weight * tx_rate
                tx_drops_min = tx_total_ml_hr * drop_factor / 60
                st.metric("Ritmo", f"{tx_total_ml_hr:.1f} mL/h", f"{tx_drops_min:.0f} gotas/min")
            tx_duration_hr = tx_volume_ml / tx_total_ml_hr if tx_total_ml_hr > 0 else 0
            st.caption(
                f"Tiempo teórico a esta velocidad constante: {tx_duration_hr:.2f} h. "
                "La fase inicial lenta dura 15–30 minutos y luego se reevalúa; el ritmo debe ajustarse a la respuesta y a las instrucciones del producto."
            )
            if tx_rate_mode == "Paciente normovolémico":
                if tx_component == "Crioprecipitado":
                    st.caption("Referencia BSAnimal para crioprecipitado: 2–4 mL/kg/h tras la fase inicial lenta.")
                elif tx_component == "Concentrado de plaquetas" and species == "Canino":
                    st.caption("Referencia BSAnimal para perros normovolémicos: 5 mL/kg/h.")
                else:
                    st.caption("Referencia del manual BSAnimal: perros normovolémicos 5–10 mL/kg/h; gatos 3–5 mL/kg/h.")
            elif tx_rate_mode == "Riesgo de sobrecarga de volumen":
                st.caption("Referencia del manual BSAnimal: 1–3 mL/kg/h, empezar en el extremo bajo y reevaluar estrechamente.")
            elif tx_rate_mode.startswith("Inicio"):
                st.caption("Referencia del manual BSAnimal: 0,25–0,5 mL/kg/h durante 15–30 min para vigilar reacciones, salvo excepciones clínicas como shock hemorrágico agudo.")
            st.warning("El cálculo de gotas supone flujo por gravedad y el factor de goteo seleccionado. Usa el equipo real indicado por el fabricante; monitoriza reacciones y sobrecarga. No transfundir sin decisión veterinaria, compatibilidad/selección del producto y protocolo del centro.")

        with st.expander("Fuente y límites de estas pautas"):
            st.markdown(
                "- [BSAnimal — Manual de medicina transfusional](https://bsanimal.eu/template/bsanimal/content/vets/haemotherapy/220203_ES.pdf): dosis y ritmos específicos descritos por ese banco, incluidos concentrado de plaquetas y crioprecipitado canino.\n"
                "- [ISFM 2021 — consenso de transfusión felina](https://doi.org/10.1177/1098612X211007071): selección/compatibilidad y manejo transfusional en gatos.\n"
                "- [Cornell — guías transfusionales](https://www.vet.cornell.edu/animal-health-diagnostic-center/laboratories/comparative-coagulation/clinical-topics/transfusion-guidelines): referencias adicionales por producto."
            )
            st.caption("Las dosis de BSAnimal corresponden a su manual/productos y no son consenso universal. La decisión de transfundir, el producto, la pauta y la velocidad final deben confirmarse con el banco de sangre y el veterinario responsable.")

    with pt_tab:
        st.subheader("Interpretador de PT y aPTT")
        st.caption("Introduce los segundos del cartucho; si conoces la exposición, indícala para afinar la orientación.")

        coag_cols = st.columns(2)
        with coag_cols[0]:
            coag_species = st.selectbox("Especie", ["Perro", "Gato"], key="coag_species")
        with coag_cols[1]:
            coag_sample = st.selectbox("Cartucho IDEXX", ["Sangre fresca", "Citrato"], key="coag_sample")

        coag_ranges = {
            ("Perro", "Sangre fresca"): {"PT": (11, 14), "aPTT": (60, 93)},
            ("Gato", "Sangre fresca"): {"PT": (13, 22), "aPTT": (60, 115)},
            ("Perro", "Citrato"): {"PT": (11, 17), "aPTT": (72, 102)},
            ("Gato", "Citrato"): {"PT": (15, 22), "aPTT": (65, 119)},
        }
        coag_ref = coag_ranges[(coag_species, coag_sample)]
        result_cols = st.columns(2)
        with result_cols[0]:
            coag_pt_text = st.text_input("PT (segundos)", placeholder="Ej.: 16,4", key="coag_pt_text")
        with result_cols[1]:
            coag_aptt_text = st.text_input("aPTT (segundos)", placeholder="Ej.: 110", key="coag_aptt_text")

        def parse_coag_value(raw):
            if not raw.strip():
                return None
            try:
                value = float(raw.strip().replace(",", "."))
                return value if 0 < value <= 350 else "invalid"
            except ValueError:
                return "invalid"

        coag_pt = parse_coag_value(coag_pt_text)
        coag_aptt = parse_coag_value(coag_aptt_text)
        coag_pt_on = coag_pt is not None and coag_pt != "invalid"
        coag_aptt_on = coag_aptt is not None and coag_aptt != "invalid"
        if coag_pt == "invalid" or coag_aptt == "invalid":
            st.error("Introduce segundos como número mayor que 0 (por ejemplo, 16,4).")

        coag_exposure = st.selectbox(
            "Tóxico o medicamento (opcional)",
            ["Desconocido / ninguno identificado", "Rodenticida anticoagulante", "Rodenticida no anticoagulante", "Heparina", "Anticoagulante oral directo (rivaroxabán, apixabán, dabigatrán)", "Antiagregante (clopidogrel, aspirina)", "Otro medicamento o tóxico"],
            key="coag_exposure",
        )
        coag_rodenticide = None
        if coag_exposure == "Rodenticida anticoagulante":
            coag_rodenticide = st.selectbox(
                "Principio activo",
                ["Desconocido", "Warfarina (acción más corta)", "Acción prolongada (brodifacoum, bromadiolona, difenacoum, difetialona, flocoumafeno)"],
                key="coag_rodenticide",
            )
        coag_other = st.text_input("Nombre del medicamento/tóxico", key="coag_other") if coag_exposure == "Otro medicamento o tóxico" else ""
        coag_bleeding = st.checkbox("Sangrado activo o paciente inestable", key="coag_bleeding")

        pt_high = coag_pt > coag_ref["PT"][1] if coag_pt_on else None
        aptt_high = coag_aptt > coag_ref["aPTT"][1] if coag_aptt_on else None
        coag_pattern = None
        if (coag_pt_on or coag_aptt_on) and coag_pt != "invalid" and coag_aptt != "invalid":
            if pt_high is True and aptt_high is True:
                coag_pattern = "both"
            elif pt_high is True and (aptt_high is False or not coag_aptt_on):
                coag_pattern = "pt"
            elif aptt_high is True and (pt_high is False or not coag_pt_on):
                coag_pattern = "aptt"
            else:
                coag_pattern = "normal"

        if coag_pattern:
            status = []
            if coag_pt_on:
                status.append(f"PT {'prolongado' if pt_high else 'en intervalo'} ({coag_ref['PT'][0]}–{coag_ref['PT'][1]} s)")
            if coag_aptt_on:
                status.append(f"aPTT {'prolongado' if aptt_high else 'en intervalo'} ({coag_ref['aPTT'][0]}–{coag_ref['aPTT'][1]} s)")
            st.markdown("**Resultado:** " + " · ".join(status))

            if coag_pattern == "pt":
                st.markdown("**Vía orientativa:** extrínseca (**VII**) ± común (**X, V, II, fibrinógeno**).")
                st.caption("Causas posibles: déficit temprano de vitamina K/rodenticida anticoagulante, déficit de VII, hepatopatía inicial, anticoagulantes o problema de muestra.")
            elif coag_pattern == "aptt":
                st.markdown("**Vía orientativa:** intrínseca (**XII, XI, IX, VIII**) ± común (**X, V, II, fibrinógeno**).")
                st.caption("Causas posibles: hemofilia A/B, déficit de XI o XII, heparina/contaminación de muestra u otras deficiencias. El déficit de XII puede prolongar aPTT sin causar hemorragia.")
            elif coag_pattern == "both":
                st.markdown("**Vías orientativas:** extrínseca, intrínseca y/o común; considerar deficiencia múltiple.")
                st.caption("Causas posibles: déficit avanzado de vitamina K/rodenticida, hepatopatía, DIC/consumo, hemorragia masiva/dilución, anticoagulantes o muestra inadecuada.")
            else:
                st.markdown("**Orientación:** el/los tiempo(s) medido(s) está(n) dentro del intervalo seleccionado; esto no descarta defectos leves, enfermedad de von Willebrand ni problemas plaquetarios.")

            if coag_exposure == "Heparina":
                st.warning("Heparina puede prolongar sobre todo el aPTT. Revisar dosis, hora y contaminación de muestra; ante sobredosificación clínicamente relevante, el veterinario puede suspenderla y valorar protamina con monitorización. El aPTT aislado no permite calcular una dosis de reversión segura.")
            elif coag_exposure.startswith("Anticoagulante oral directo"):
                st.warning("PT/aPTT pueden ser normales o alterarse de forma variable con anticoagulantes orales directos; no cuantifican fiablemente el efecto. Registrar fármaco/hora y consultar laboratorio o toxicología para prueba específica y manejo.")
            elif coag_exposure.startswith("Antiagregante"):
                st.info("Clopidogrel y aspirina suelen afectar función plaquetaria sin prolongar PT/aPTT. Si hay sangrado, revisar recuento/frotis y considerar evaluación de función plaquetaria.")
            elif coag_pattern == "pt":
                st.caption("Siguiente paso: revisar muestra y valorar vitamina K, función hepática y factor VII. Si hay hemorragia importante, el veterinario puede valorar plasma mientras confirma la causa.")
            elif coag_pattern == "aptt":
                st.caption("Siguiente paso: descartar heparina/contaminación y valorar factores VIII, IX, XI y XII. Si se confirma déficit hemorrágico, elegir hemoderivado según diagnóstico y producto disponible.")
            elif coag_pattern == "both":
                st.caption("Siguiente paso: investigar déficit múltiple, hepatopatía y DIC (fibrinógeno, plaquetas, D-dímero). Tratar la causa y valorar plasma si hay sangrado importante.")
            else:
                st.caption("Si hay signos de sangrado, revisar plaquetas/frotis y hemostasia primaria; tiempos en intervalo no descartan esos problemas.")


        if coag_exposure == "Rodenticida anticoagulante":
            st.markdown("### Pauta publicada para el tóxico seleccionado")
            if coag_rodenticide == "Warfarina (acción más corta)":
                st.caption("Warfarina suele requerir una duración menor que los anticoagulantes de acción prolongada; verificar el principio activo de la etiqueta.")
            elif coag_rodenticide == "Acción prolongada (brodifacoum, bromadiolona, difenacoum, difetialona, flocoumafeno)":
                st.caption("Los compuestos de acción prolongada suelen requerir cursos más largos y control de PT después de suspender vitamina K1.")
            else:
                st.caption("Si no se identifica el principio activo, las fuentes clínicas suelen manejar la duración con cautela como exposición potencialmente prolongada.")

            coag_protocol = st.selectbox(
                "Protocolo de referencia (las pautas publicadas varían)",
                ["Centro Antivenenos (Bélgica): carga SC y mantenimiento oral", "MSD Veterinary Manual (2025): pauta oral", "Cornell: pauta SC inicial y cambio a oral"],
                key="coag_k1_protocol",
            )
            if coag_protocol.startswith("Centro Antivenenos"):
                load_dose, maint_dose = 5.0, 2.5
                st.markdown("**Ejemplo de pauta:** carga 5 mg/kg SC una vez (el centro indica que puede repetirse ese día en determinadas circunstancias); después 2,5 mg/kg por vía oral cada 12 h **o** 5 mg/kg oral cada 24 h. Duración habitual 2–4 semanas; para brodifacoum/acción prolongada, generalmente al menos 4 semanas. Administrar la dosis oral con alimento que contenga grasa.")
                freq_choice = st.radio("Mantenimiento oral", ["2,5 mg/kg cada 12 h", "5 mg/kg cada 24 h"], horizontal=True, key="coag_k1_freq_be")
                maint_dose = 2.5 if freq_choice.startswith("2,5") else 5.0
            elif coag_protocol.startswith("MSD"):
                load_dose, maint_dose = None, 2.5
                freq_choice = st.radio("Pauta oral", ["2,5 mg/kg cada 12 h", "5 mg/kg cada 24 h"], horizontal=True, key="coag_k1_freq_msd")
                maint_dose = 2.5 if freq_choice.startswith("2,5") else 5.0
                duration = "14 días suele bastar para warfarina" if coag_rodenticide == "Warfarina (acción más corta)" else "28 días como pauta inicial de referencia"
                st.markdown(f"**Ejemplo de pauta:** {freq_choice} por vía oral durante {duration}. Repetir PT 2–3 días después de terminar y prolongar el tratamiento si sigue prolongado.")
            else:
                load_dose, maint_dose = 2.2, 1.1
                st.markdown("**Ejemplo de pauta:** carga 2,2 mg/kg SC; luego 1,1 mg/kg SC cada 12 h hasta controlar el sangrado, y después 1,1 mg/kg oral cada 12 h. Cornell describe alrededor de 1 semana para warfarina y un curso de hasta 6 semanas con reducción progresiva para anticoagulantes prolongados. Es un protocolo distinto de los anteriores.")

            weight_text = st.text_input("Peso del paciente (kg), para calcular los mg por dosis", key="coag_k1_weight")
            try:
                patient_weight = float(weight_text.strip().replace(",", ".")) if weight_text.strip() else None
                if patient_weight is not None and not 0 < patient_weight <= 200:
                    raise ValueError
            except ValueError:
                patient_weight = None
                if weight_text.strip():
                    st.error("Introduce un peso válido en kg.")
            if patient_weight:
                if load_dose:
                    st.metric("Dosis de carga de referencia", f"{load_dose * patient_weight:.1f} mg", f"{load_dose:g} mg/kg")
                oral_mg = maint_dose * patient_weight
                st.metric("Dosis oral de mantenimiento", f"{oral_mg:.1f} mg por toma", f"{maint_dose:g} mg/kg")
                show_konakion_volume = st.checkbox("Ver equivalencia oral para Konakion 10 mg/mL", key="coag_k1_show_volume")
                if show_konakion_volume:
                    st.metric("Volumen oral equivalente", f"{oral_mg / 10:.2f} mL por toma", "cálculo para 10 mg/mL")
            st.caption("Estas son pautas publicadas para exposición confirmada/sospechada; no se deducen del PT/aPTT. Konakion 10 mg/mL en España está autorizado por vía oral o IV; no copies automáticamente una pauta SC a esa presentación. El volumen mostrado es solo la equivalencia matemática de la dosis oral. La vitamina K1 tarda horas en actuar; una hemorragia grave puede requerir reposición de factores con plasma.")
        elif coag_exposure == "Rodenticida no anticoagulante":
            st.warning("Brometalina, colecalciferol y fosfuros no son antagonistas de vitamina K: la vitamina K1 no es el antídoto. PT/aPTT no identifican ni guían el tratamiento de esos tóxicos; identificar el ingrediente y consultar toxicología veterinaria de urgencia.")

        if coag_bleeding:
            st.error("Sangrado activo o inestabilidad requiere valoración veterinaria urgente; no esperar a que el cálculo identifique la causa.")
        st.caption("Orientación por patrón, no diagnóstico ni prescripción. El intervalo depende de la especie y del cartucho seleccionado.")

        with st.expander("Intervalos y fuentes"):
            st.markdown(
                f"**{coag_species} · {coag_sample}:** PT {coag_ref['PT'][0]}–{coag_ref['PT'][1]} s; aPTT {coag_ref['aPTT'][0]}–{coag_ref['aPTT'][1]} s.\n\n"
                "- [IDEXX Coag Dx España: cartuchos PT/aPTT](https://www.idexx.es/es/veterinary/analyzers/coag-dx-analyzer/)\n"
                "- [Centro Antivenenos de Bélgica: pautas veterinarias de rodenticidas anticoagulantes](https://www.centreantipoisons.be/tox-infos/intoxication-aux-raticides-anticoagulants-chez-le-chien-et-le-chat-pour-les-veterinaires/)\n"
                "- [MSD Veterinary Manual, revisado en 2025: tratamiento y seguimiento](https://www.msdvetmanual.com/toxicology/rodenticide-poisoning/anticoagulant-rodenticide-poisoning-in-animals)\n"
                "- [Cornell Comparative Coagulation: protocolo alternativo de vitamina K1](https://www.vet.cornell.edu/animal-health-diagnostic-center/laboratories/comparative-coagulation/clinical-topics/vitamin-k-therapy)\n"
                "- [Paulin et al., Canadian Veterinary Journal (2024), 349 perros: práctica clínica y resultados](https://pubmed.ncbi.nlm.nih.gov/38694735/)\n"
                "- [Dartencet et al., Journal of Veterinary Emergency and Critical Care (2026), 58 perros/gatos: estudio retrospectivo de formulación IV VK-LSE](https://pubmed.ncbi.nlm.nih.gov/42189143/)\n"
                "- [AEMPS: ficha técnica de Konakion 10 mg/mL y vías autorizadas](https://cima.aemps.es/cima/dochtml/ft/27262/)\n"
                "- [IDEXX: insertos y recursos Coag Dx](https://www.idexx.com/en/veterinary/support/documents-resources/coag-dx-analyzer-manuals-and-resources/)"
            )
st.markdown('<div id="interpretacion-gases"></div>', unsafe_allow_html=True)
with st.expander("Interpretación de gases arteriales y venosos", expanded=False):
    # Interpretador de gases sanguíneos — IDEXX VetStat (perros y gatos)
    st.divider()
    st.header("🫁 Interpretación de gases arteriales y venosos")
    st.caption(
        "Orientación ácido–base para perros y gatos. Introduce los resultados del mismo informe y selecciona especie y muestra; "
        "la interpretación no sustituye la evaluación clínica ni los intervalos impresos por el analizador."
    )
    st.caption("No existe una guía de consenso única y reciente que establezca fármacos y dosis para todos los trastornos ácido–base veterinarios. La app identifica cuándo una fuente da una pauta y cuándo la evidencia solo permite recomendar tratar la causa.")
    st.markdown(
        "**Accesos directos a los apartados:** [Fluidoterapia](#calculadora-fluidoterapia) · "
        "[Suplementación IV de KCl](#potasio-kcl) · [Cálculo de CRI](#cri-calculo) · "
        "[Curva de glucosa](#curva-glucosa) · [Apoyo renal](#apoyo-renal) · "
        "[Hematología y coagulación](#hematologia-coagulacion)"
    )
    st.warning(
        "Apoyo a la decisión veterinaria, no diagnóstico ni prescripción. La prioridad es identificar y tratar la causa. "
        "No administres bicarbonato, fármacos ni bolos de fluidos solo por el pH o el anion gap."
    )

    with st.expander("¿Cuándo conviene medir gases y qué muestra elegir?", expanded=False):
        st.markdown(
            "La gasometría es más útil cuando responde una pregunta clínica concreta, ayuda a priorizar pruebas/tratamiento o permite seguir una intervención. No es necesario pedirla de rutina a todo paciente estable."
        )
        st.markdown("#### Situaciones en las que suele aportar información")
        st.markdown(
            "- **Dificultad respiratoria o sospecha de fallo respiratorio:** disnea, cianosis, respiración anormal, enfermedad pulmonar/vía aérea, derrame pleural, edema pulmonar, trauma torácico o deterioro respiratorio. Si se necesita valorar oxigenación (PaO₂), se requiere muestra arterial.\n"
            "- **Oxígeno suplementario, anestesia, intubación o ventilación mecánica:** para evaluar ventilación/CO₂ y, con sangre arterial, oxigenación; repetir según evolución y cambios del soporte.\n"
            "- **Shock, perfusión deficiente o paciente crítico:** colapso, hipotensión, pulsos débiles, alteración del estado mental, sepsis, hemorragia, deshidratación grave o parada/reanimación. Puede ayudar a valorar acidemia, ventilación, lactato y respuesta a la estabilización.\n"
            "- **Sospecha de trastorno metabólico importante:** cetoacidosis/diabetes descompensada, enfermedad renal/uremia, vómitos o diarrea intensos/prolongados, obstrucción gastrointestinal, intoxicaciones, convulsiones prolongadas o alteraciones relevantes de electrolitos.\n"
            "- **Seguimiento de una intervención o cambio clínico:** después de corregir perfusión/oxigenación, modificar ventilación u oxígeno, administrar bicarbonato en un caso seleccionado, o cuando el paciente empeora pese al tratamiento. Interpretar tendencias con muestras comparables."
        )
        st.info(
            "**Consenso específico sobre sepsis (2026):** en perros con infección se sugiere medir gases, electrolitos y lactato para ayudar a identificar sepsis o gravedad; esos resultados no son requisito para diagnosticar sepsis. En gatos, el consenso considera insuficiente la evidencia para recomendarlo con ese fin."
        )
        st.info(
            "**Parada cardiorrespiratoria (RECOVER 2024):** el consenso prioriza capnografía (ETCO₂) durante RCP y lactato seriado tras retorno de circulación. La consideración de bicarbonato cuando el pH medido es <7 se limita a RCP prolongada; no es una pauta general para cualquier paciente crítico."
        )
        st.markdown("#### Arterial o venosa")
        st.markdown(
            "- **Arterial:** preferirla cuando la pregunta principal es si el pulmón está oxigenando adecuadamente o se necesita PaO₂/gradiente alveoloarterial. Es también útil para ventilación y ácido–base.\n"
            "- **Venosa central o yugular:** suele bastar para orientar pH, bicarbonato y estado ácido–base; el CO₂ venoso puede ayudar a estimar ventilación, pero no sustituye PaCO₂ en todos los casos.\n"
            "- **Venosa periférica:** es más sencilla y puede servir para ácido–base en muchos pacientes; con perfusión periférica mala, el pH y pCO₂ de esa extremidad pueden diferir del estado sistémico.\n"
            "- **No uses PvO₂ o saturación venosa para descartar hipoxemia arterial.** En shock grave o tras parada, las diferencias arterio-venosas pueden aumentar. Si el paciente está inestable, estabilizar no debe retrasarse para obtener la muestra."
        )
        st.caption("Combina la gasometría con exploración, pulsioximetría, electrolitos, lactato y otras pruebas. La elección del sitio de muestra, el manejo preanalítico y la repetición corresponden al equipo veterinario.")
        st.markdown("#### Fuentes para estas indicaciones")
        st.markdown(
            "- [IDEXX VetStat — guía oficial del operador](https://www.idexx.com/files/vetstat-operators-guide-en.pdf): fuente primaria del equipo; indica que la muestra arterial se necesita para interpretar pO₂ y que la venosa sirve para los demás parámetros del cassette.\n"
            "- [MSD Veterinary Manual — monitorización del paciente crítico](https://www.msdvetmanual.com/emergency-medicine-and-critical-care/monitoring-the-critically-ill-small-animal/monitoring-the-critically-ill-small-animal-using-the-rule-of-20): evaluación de hipoxemia/hipercarbia y seguimiento de pacientes con compromiso respiratorio.\n"
            "- [JVEC (2026) — perros con hiperlactatemia, 3.866 casos](https://doi.org/10.1111/vec.70148): estudio retrospectivo que documenta trastornos ácido–base en pacientes de urgencias; apoya interpretar lactato y gasometría dentro del cuadro clínico, no como cribado aislado.\n"
            "- [Consenso JVEC (2026) — definición y criterios clínicos de sepsis en perros y gatos](https://doi.org/10.1111/vec.70129): sugiere gases, electrolitos y lactato para apoyar identificación/gravedad en perros con infección; evidencia insuficiente para esa recomendación en gatos.\n"
            "- [RECOVER (2024) — consenso internacional de RCP y monitorización](https://doi.org/10.1111/vec.13391): específico de parada cardiorrespiratoria y cuidados periparada, no una indicación universal de gasometría para todos los críticos.\n"
            "- [JVEC (2025) — perros y gatos con cetosis diabética, 96 casos](https://doi.org/10.1111/vec.13447): estudio clínico retrospectivo con gasometría venosa y análisis ácido–base.\n"
            "- [JVEC (2026) — dilatación-vólvulo gástrico, 100 perros](https://doi.org/10.1111/vec.70108): estudio de urgencias con gases venosos y análisis ácido–base.\n"
            "- [JVMS (2015) — comparación de sangre venosa central y arterial en perros y gatos](https://doi.org/10.1292/jvms.14-0503): comparación pareada pequeña (6 perros y 5 gatos); muestra por qué no deben tratarse los valores arteriales y venosos como intercambiables."
        )

    GAS_VETSTAT_REFERENCE = {
        ("Canino", "Arterial"): {"pH": (7.36, 7.44), "pCO2": (36, 44), "HCO3": (24, 26)},
        ("Canino", "Venosa"): {"pH": (7.34, 7.46), "pCO2": (32, 49), "HCO3": (20, 29)},
        ("Felino", "Arterial"): {"pH": (7.36, 7.44), "pCO2": (28, 32), "HCO3": (20, 22)},
        ("Felino", "Venosa"): {"pH": (7.33, 7.41), "pCO2": (34, 38), "HCO3": (22, 24)},
    }

    gas_ctx1, gas_ctx2 = st.columns(2)
    with gas_ctx1:
        gas_species = st.selectbox("Especie para la gasometría", ["Canino", "Felino"], key="gas_species")
    with gas_ctx2:
        gas_sample = st.selectbox("Tipo de muestra", ["Arterial", "Venosa"], key="gas_sample")

    gas_ref = GAS_VETSTAT_REFERENCE[(gas_species, gas_sample)]
    gas_range_key = f"{gas_species.lower()}_{gas_sample.lower()}"
    st.caption("Se muestran intervalos iniciales de IDEXX VetStat. Confirma los del equipo/cassette y edítalos abajo si tu laboratorio usa otros.")
    with st.expander("Intervalos de referencia para esta especie y muestra", expanded=False):
        gr1, gr2, gr3 = st.columns(3)
        with gr1:
            gas_ph_low = st.number_input("pH mínimo", value=float(gas_ref["pH"][0]), step=0.01, format="%.2f", key=f"gas_ph_low_{gas_range_key}")
            gas_ph_high = st.number_input("pH máximo", value=float(gas_ref["pH"][1]), step=0.01, format="%.2f", key=f"gas_ph_high_{gas_range_key}")
        with gr2:
            gas_pco2_ref_low = st.number_input("pCO₂ mínimo (mmHg)", value=float(gas_ref["pCO2"][0]), step=1.0, key=f"gas_pco2_low_{gas_range_key}")
            gas_pco2_ref_high = st.number_input("pCO₂ máximo (mmHg)", value=float(gas_ref["pCO2"][1]), step=1.0, key=f"gas_pco2_high_{gas_range_key}")
        with gr3:
            gas_hco3_ref_low = st.number_input("HCO₃⁻ mínimo (mmol/L)", value=float(gas_ref["HCO3"][0]), step=1.0, key=f"gas_hco3_low_{gas_range_key}")
            gas_hco3_ref_high = st.number_input("HCO₃⁻ máximo (mmol/L)", value=float(gas_ref["HCO3"][1]), step=1.0, key=f"gas_hco3_high_{gas_range_key}")
        st.caption("Los intervalos IDEXX VetStat publicados para perros y gatos varían entre sangre arterial y venosa. El HCO₃⁻ se calcula en el analizador; confirma los valores locales antes de interpretarlos.")

    with st.expander("Qué significa cada parámetro", expanded=True):
        st.markdown(
            "- **pH:** resume el equilibrio ácido–base final de la muestra. Un pH bajo indica **acidemia** y uno alto, **alcalemia**, comparados con el intervalo de esa especie y tipo de muestra. Acidosis y alcalosis son los procesos que empujan el pH; no son sinónimos del valor medido.\n"
            "- **pCO₂:** si la muestra es arterial corresponde a PaCO₂; si es venosa, PvCO₂. El CO₂ forma ácido carbónico y es el componente respiratorio. Retener CO₂ (pCO₂ alto) tiende a acidificar; eliminar más CO₂ (pCO₂ bajo) tiende a alcalinizar. La ventilación y la enfermedad pulmonar/vía aérea influyen en este valor.\n"
            "- **HCO₃⁻ (bicarbonato):** es una base del sistema tampón y representa el componente metabólico en la interpretación convencional. Si baja, tiende a acidificar; si sube, tiende a alcalinizar. Lo regulan sobre todo los riñones y también cambia por pérdidas digestivas y otros procesos. En VetStat es un valor calculado a partir del pH y pCO₂, no una medición independiente.\n"
            "- **Exceso de bases (BE):** estima el componente metabólico no respiratorio. Un BE negativo indica déficit de base (dirección acidificante); uno positivo, exceso de base (dirección alcalinizante). Es complementario y depende del cálculo del analizador.\n"
            "- **Na⁺ (sodio):** principal catión extracelular; ayuda a valorar agua/electrolitos y participa en el cálculo del anion gap. No determina por sí solo si el trastorno primario es respiratorio o metabólico.\n"
            "- **K⁺ (potasio):** catión importante para función muscular y cardíaca. Puede alterarse con trastornos ácido–base y es parte de la fórmula de anion gap que usa VetStat. Interpreta cambios relevantes con ECG y contexto clínico.\n"
            "- **Cl⁻ (cloro):** anión extracelular importante para la diferencia de iones fuertes. Un cloro relativamente alto puede reducir esa diferencia y favorecer acidosis metabólica hiperclorémica; la pérdida de cloro, por ejemplo por vómitos, puede mantener una alcalosis metabólica. También entra en el cálculo del anion gap.\n"
            "- **Anion gap (AG):** diferencia calculada entre cationes y aniones medidos; aproxima aniones no medidos, como lactato, cetonas o aniones urémicos. VetStat usa **(Na⁺ + K⁺) − (Cl⁻ + HCO₃⁻)**. Un AG alto orienta a investigar, pero no identifica por sí mismo la causa; la hipoalbuminemia puede reducirlo.\n"
            "- **Lactato:** producto del metabolismo celular que puede aumentar por hipoperfusión/hipoxia, pero también por convulsiones, esfuerzo, catecolaminas, enfermedad hepática u otras causas. Puede contribuir a un AG alto. Se interpreta con perfusión, oxigenación, enfermedad y tendencia; un valor aislado no diagnostica shock.\n"
            "- **pO₂ (si aparece en el informe):** presión parcial de oxígeno. La PaO₂ arterial ayuda a valorar oxigenación pulmonar; la PvO₂ venosa refleja también extracción de oxígeno por los tejidos y no sirve por sí sola para valorar oxigenación arterial.\n"
            "- **SO₂ / saturación de O₂ (si aparece):** porcentaje de hemoglobina unida a oxígeno, calculado o medido según el analizador. En muestra venosa representa sangre después de la extracción tisular, no sustituye la saturación arterial.\n"
            "- **tHb (si aparece):** hemoglobina total; ayuda a estimar capacidad de transporte de oxígeno junto con saturación y perfusión, pero no clasifica el trastorno ácido–base.\n"
            "- **tCO₂ (si aparece):** dióxido de carbono total; incluye principalmente bicarbonato más CO₂ disuelto. En química sérica suele aproximarse al bicarbonato, pero método y tipo de muestra pueden causar diferencias.\n"
            "- **Ca²⁺ ionizado (si aparece):** fracción biológicamente activa del calcio. La alcalemia puede reducir el calcio ionizado y la acidemia puede aumentarlo por cambios en la unión a proteínas; interpretar el resultado medido y el intervalo del equipo."
        )
        st.markdown("#### Regla rápida: qué componente empuja el pH")
        st.markdown(
            "- **pCO₂ alto → pH tiende a bajar:** componente respiratorio acidificante; piensa en hipoventilación, obstrucción, enfermedad pulmonar o depresión del centro respiratorio.\n"
            "- **pCO₂ bajo → pH tiende a subir:** componente respiratorio alcalinizante; piensa en hiperventilación por dolor, estrés, hipoxemia, fiebre o enfermedad sistémica.\n"
            "- **HCO₃⁻ bajo → pH tiende a bajar:** componente metabólico acidificante; investiga pérdida de bicarbonato, lactato/cetonas, enfermedad renal, tóxicos y cloro.\n"
            "- **HCO₃⁻ alto → pH tiende a subir:** componente metabólico alcalinizante; investiga vómitos/pérdida de cloro, diuréticos, contracción de volumen o aporte de álcalis."
        )
        st.markdown("#### Cómo reconocer el trastorno primario")
        st.markdown(
            "1. Compara el pH con el intervalo de referencia de la especie y la muestra para decidir si hay acidemia, alcalemia o pH en intervalo.\n"
            "2. Mira qué componente acompaña esa dirección: pH bajo + HCO₃⁻ bajo sugiere acidosis metabólica; pH bajo + pCO₂ alto sugiere acidosis respiratoria. pH alto + HCO₃⁻ alto sugiere alcalosis metabólica; pH alto + pCO₂ bajo sugiere alcalosis respiratoria.\n"
            "3. El otro componente puede moverse en sentido contrario como compensación. Si ambos componentes empujan el pH hacia la misma dirección, sospecha trastorno mixto. La compensación no se debe dar por adecuada sin compararla con una fórmula/protocolo veterinario y el tiempo de evolución.\n"
            "4. Un pH dentro del intervalo no excluye enfermedad: dos trastornos opuestos pueden equilibrarlo. Revisa electrolitos, AG, lactato, muestra y evolución clínica."
        )

    with st.form("gas_interpretation_form"):
        gas1, gas2, gas3 = st.columns(3)
        with gas1:
            gas_ph = st.number_input("pH", min_value=0.0, max_value=14.0, value=0.0, step=0.01, format="%.2f", key="gas_ph", help="Introduce 0 si no está disponible.")
            gas_pco2 = st.number_input("pCO₂ (mmHg)", min_value=0.0, value=0.0, step=0.1, format="%.1f", key="gas_pco2", help="Introduce 0 si no está disponible.")
        with gas2:
            gas_hco3 = st.number_input("HCO₃⁻ (mmol/L)", min_value=0.0, value=0.0, step=0.1, format="%.1f", key="gas_hco3", help="Introduce 0 si no está disponible.")
            gas_be = st.number_input("Exceso de bases (mmol/L; opcional)", value=0.0, step=0.5, format="%.1f", key="gas_be", help="Déjalo en 0 si no se midió o calculó.")
        with gas3:
            gas_na = st.number_input("Na⁺ (mmol/L; para AG)", min_value=0.0, value=0.0, step=0.1, format="%.1f", key="gas_na")
            gas_k = st.number_input("K⁺ (mmol/L; para AG VetStat)", min_value=0.0, value=0.0, step=0.1, format="%.1f", key="gas_k")
            gas_cl = st.number_input("Cl⁻ (mmol/L; para AG)", min_value=0.0, value=0.0, step=0.1, format="%.1f", key="gas_cl")
        gas4, gas5, gas6 = st.columns(3)
        with gas4:
            gas_machine_ag = st.number_input("Anion gap del equipo (mmol/L; opcional)", min_value=0.0, value=0.0, step=0.1, format="%.1f", key="gas_machine_ag", help="Si lo introduces, se usa como resultado principal; si no, se calcula cuando hay datos suficientes.")
        with gas5:
            gas_ag_upper = st.number_input("Límite superior de AG de tu laboratorio (opcional)", min_value=0.0, value=0.0, step=0.5, format="%.1f", key="gas_ag_upper", help="VetStat informa AG calculado, pero no asigna un intervalo de referencia universal. Introduce aquí el límite validado por tu laboratorio para habilitar la clasificación.")
        with gas6:
            gas_lactate = st.number_input("Lactato (mmol/L; opcional)", min_value=0.0, value=0.0, step=0.1, format="%.1f", key="gas_lactate")
        gas_stabilized = st.checkbox(
            "Perfusión y oxigenación corregidas; persiste acidosis metabólica grave",
            key="gas_stabilized",
            help="Marca solo tras evaluación clínica y tratamiento inicial. No usar la casilla como criterio aislado para administrar bicarbonato.",
        )
        gas_bicarb_target = st.selectbox(
            "Objetivo inicial de HCO₃⁻ si el veterinario decide usar bicarbonato",
            [10.0, 15.0],
            format_func=lambda value: f"{value:.0f} mmol/L",
            key="gas_bicarb_target",
        )
        gas_refractory_alkalosis = st.checkbox(
            "Alcalosis metabólica confirmada, persistente y refractaria tras corregir causa, volumen y electrolitos",
            key="gas_refractory_alkalosis",
            help="No marcar para una alteración aislada ni antes de corregir hipocloremia/hipopotasemia y valorar el estado de volumen.",
        )
        gas_submit = st.form_submit_button("Interpretar resultados", type="primary")

    if gas_submit:
        if gas_ph <= 0 and gas_hco3 <= 0 and gas_pco2 <= 0:
            st.info("Introduce al menos pH y uno de los componentes (pCO₂ o HCO₃⁻) para orientar el trastorno.")
        else:
            gas_pH_acidemia = gas_ph > 0 and gas_ph < gas_ph_low
            gas_pH_alkalemia = gas_ph > gas_ph_high
            gas_co2_high = gas_pco2 > 0 and gas_pco2 > gas_pco2_ref_high
            gas_co2_low = gas_pco2 > 0 and gas_pco2 < gas_pco2_ref_low
            gas_hco3_low_flag = gas_hco3 > 0 and gas_hco3 < gas_hco3_ref_low
            gas_hco3_high_flag = gas_hco3 > 0 and gas_hco3 > gas_hco3_ref_high

            gas_patterns = []
            if gas_pH_acidemia:
                if gas_hco3_low_flag and gas_co2_high:
                    gas_patterns.append("Acidemia con componentes metabólico y respiratorio en dirección acidificante: trastorno mixto probable.")
                elif gas_hco3_low_flag:
                    gas_patterns.append("Acidemia con componente metabólico (HCO₃⁻ bajo); valorar compensación respiratoria y causa primaria.")
                elif gas_co2_high:
                    gas_patterns.append("Acidemia con componente respiratorio (pCO₂ alto); valorar compensación metabólica y causa primaria.")
                else:
                    gas_patterns.append("Acidemia por pH, pero los componentes disponibles no muestran el patrón típico; revisa muestra, unidades y trastorno mixto.")
            elif gas_pH_alkalemia:
                if gas_hco3_high_flag and gas_co2_low:
                    gas_patterns.append("Alcalemia con componentes metabólico y respiratorio en dirección alcalinizante: trastorno mixto probable.")
                elif gas_hco3_high_flag:
                    gas_patterns.append("Alcalemia con componente metabólico (HCO₃⁻ alto); valorar compensación respiratoria y causa primaria.")
                elif gas_co2_low:
                    gas_patterns.append("Alcalemia con componente respiratorio (pCO₂ bajo); valorar compensación metabólica y causa primaria.")
                else:
                    gas_patterns.append("Alcalemia por pH, pero los componentes disponibles no muestran el patrón típico; revisa muestra, unidades y trastorno mixto.")
            elif gas_ph > 0:
                gas_patterns.append("pH dentro del intervalo seleccionado. Puede haber compensación o trastorno mixto; un pH normal no excluye alteración ácido–base.")
                if gas_hco3_low_flag and gas_co2_high:
                    gas_patterns.append("HCO₃⁻ bajo junto con pCO₂ alto sugiere dos componentes acidificantes pese al pH en intervalo.")
                elif gas_hco3_high_flag and gas_co2_low:
                    gas_patterns.append("HCO₃⁻ alto junto con pCO₂ bajo sugiere dos componentes alcalinizantes pese al pH en intervalo.")

            gas_ag = gas_machine_ag if gas_machine_ag > 0 else None
            gas_ag_formula = "resultado introducido del equipo"
            if gas_ag is None and gas_na > 0 and gas_cl > 0 and gas_hco3 > 0:
                if gas_k > 0:
                    gas_ag = (gas_na + gas_k) - (gas_cl + gas_hco3)
                    gas_ag_formula = "(Na⁺ + K⁺) − (Cl⁻ + HCO₃⁻), fórmula IDEXX VetStat"
                else:
                    gas_ag = gas_na - (gas_cl + gas_hco3)
                    gas_ag_formula = "Na⁺ − (Cl⁻ + HCO₃⁻), sin K⁺; no equivale al cálculo VetStat"

            st.subheader("Interpretación orientativa")
            if gas_ph > 0:
                gas_ph_label = "acidemia" if gas_pH_acidemia else "alcalemia" if gas_pH_alkalemia else "pH dentro del intervalo"
                st.metric("Estado del pH", f"{gas_ph_label} · {gas_ph:.2f}", f"Referencia {gas_ph_low:.2f}–{gas_ph_high:.2f}")
            for gas_pattern in gas_patterns:
                st.markdown(f"- {gas_pattern}")
            with st.expander("¿Por qué es ácida/básica y respiratoria/metabólica?", expanded=True):
                st.markdown(
                    f"1. **El pH determina el estado observado:** en esta muestra, el intervalo seleccionado es {gas_ph_low:.2f}–{gas_ph_high:.2f}. "
                    "Un pH bajo se llama *acidemia* y uno alto *alcalemia*. Acidemia/alcalemia describen el resultado medido; *acidosis/alcalosis* nombran los procesos que empujan el pH hacia abajo o hacia arriba."
                )
                st.markdown(
                    "2. **El pCO₂ representa el componente respiratorio:** el CO₂ forma ácido carbónico en sangre. Si sube, tiende a bajar el pH; si baja, tiende a subirlo. La ventilación regula cuánto CO₂ se elimina."
                )
                st.markdown(
                    "3. **El HCO₃⁻ representa el componente metabólico en la lectura convencional:** es una base del sistema tampón. Si baja, tiende a bajar el pH; si sube, tiende a elevarlo. Riñones, pérdidas digestivas y otros procesos metabólicos cambian su concentración. En VetStat, el HCO₃⁻ del informe es calculado a partir del pH y el pCO₂, no es una medición independiente."
                )
                if gas_hco3_low_flag:
                    st.write(f"- En este resultado, HCO₃⁻ = {gas_hco3:.1f} mmol/L está por debajo del intervalo elegido ({gas_hco3_ref_low:.1f}–{gas_hco3_ref_high:.1f}); por eso aporta una dirección metabólica acidificante.")
                elif gas_hco3_high_flag:
                    st.write(f"- En este resultado, HCO₃⁻ = {gas_hco3:.1f} mmol/L está por encima del intervalo elegido ({gas_hco3_ref_low:.1f}–{gas_hco3_ref_high:.1f}); por eso aporta una dirección metabólica alcalinizante.")
                elif gas_hco3 > 0:
                    st.write(f"- HCO₃⁻ = {gas_hco3:.1f} mmol/L está dentro del intervalo seleccionado; no muestra una desviación metabólica evidente según ese límite.")
                if gas_co2_high:
                    st.write(f"- pCO₂ = {gas_pco2:.1f} mmHg está por encima del intervalo elegido ({gas_pco2_ref_low:.1f}–{gas_pco2_ref_high:.1f}); retener CO₂ aporta una dirección respiratoria acidificante.")
                elif gas_co2_low:
                    st.write(f"- pCO₂ = {gas_pco2:.1f} mmHg está por debajo del intervalo elegido ({gas_pco2_ref_low:.1f}–{gas_pco2_ref_high:.1f}); eliminar más CO₂ aporta una dirección respiratoria alcalinizante.")
                elif gas_pco2 > 0:
                    st.write(f"- pCO₂ = {gas_pco2:.1f} mmHg está dentro del intervalo seleccionado; no muestra una desviación respiratoria evidente según ese límite.")
                if gas_pH_acidemia and gas_hco3_low_flag and gas_co2_low:
                    st.info("El HCO₃⁻ bajo explica una dirección acidificante; el pCO₂ bajo va en dirección contraria y puede ser compensación respiratoria. Para confirmar si compensa adecuadamente o existe un segundo trastorno, calcula la compensación con un método veterinario validado.")
                elif gas_pH_acidemia and gas_co2_high and gas_hco3_high_flag:
                    st.info("El pCO₂ alto explica una dirección acidificante; el HCO₃⁻ alto va en dirección contraria y puede ser compensación metabólica. Una respuesta fuera de lo esperado puede indicar un trastorno adicional.")
                elif gas_pH_alkalemia and gas_hco3_high_flag and gas_co2_high:
                    st.info("El HCO₃⁻ alto explica una dirección alcalinizante; el pCO₂ alto va en dirección contraria y puede ser compensación respiratoria.")
                elif gas_pH_alkalemia and gas_co2_low and gas_hco3_low_flag:
                    st.info("El pCO₂ bajo explica una dirección alcalinizante; el HCO₃⁻ bajo va en dirección contraria y puede ser compensación metabólica.")
                elif (gas_pH_acidemia and gas_hco3_low_flag and gas_co2_high) or (gas_pH_alkalemia and gas_hco3_high_flag and gas_co2_low):
                    st.info("Ambos componentes empujan el pH en la misma dirección; esto apoya un trastorno mixto, aunque debe confirmarse con el contexto, compensación esperada y calidad de muestra.")
                elif gas_ph > 0 and not gas_pH_acidemia and not gas_pH_alkalemia and gas_hco3_low_flag and gas_co2_low:
                    st.info("Con pH en intervalo, HCO₃⁻ bajo y pCO₂ bajo pueden representar acidosis metabólica con compensación respiratoria o dos trastornos simultáneos. Comprueba la compensación esperada y la evolución.")
                elif gas_ph > 0 and not gas_pH_acidemia and not gas_pH_alkalemia and gas_hco3_high_flag and gas_co2_high:
                    st.info("Con pH en intervalo, HCO₃⁻ alto y pCO₂ alto pueden representar acidosis respiratoria con compensación metabólica o dos trastornos simultáneos. Comprueba la compensación esperada y la evolución.")
                st.caption("La compensación no suele normalizar por completo el pH. Un pH dentro del intervalo no excluye dos procesos simultáneos; compara siempre con una respuesta compensatoria validada para perros/gatos y para sangre arterial/venosa.")
            if gas_be != 0:
                st.caption(f"Exceso de bases introducido: {gas_be:+.1f} mmol/L; úsalo como dato complementario junto con HCO₃⁻, pCO₂ y el contexto.")

            if gas_ag is not None:
                st.metric("Anion gap", f"{gas_ag:.1f} mmol/L", gas_ag_formula)
                if gas_ag_upper > 0:
                    st.write("**AG:** " + ("por encima del límite de referencia introducido." if gas_ag > gas_ag_upper else "no supera el límite superior introducido."))
                    if gas_ag > gas_ag_upper:
                        st.info("Un AG elevado apoya acumulación de aniones no medidos, pero no identifica la causa. Correlaciona con lactato, β-hidroxibutirato/cetonas, función renal, tóxicos y evolución. La hipoalbuminemia puede reducir el AG.")
                else:
                    st.caption("No se clasifica como alto/bajo porque no se introdujo el límite superior de referencia del laboratorio. El VetStat calcula AG como (Na⁺ + K⁺) − (Cl⁻ + HCO₃⁻); sus parámetros calculados, salvo HCO₃⁻, no tienen intervalo de referencia universal en la guía del equipo.")
            if gas_lactate > 0:
                st.write(f"**Lactato introducido:** {gas_lactate:.1f} mmol/L. Valora perfusión, oxigenación y causa; interprétalo con el intervalo del analizador y la tendencia.")

            st.markdown("#### Qué orientar / revisar")
            if gas_pH_acidemia or gas_hco3_low_flag:
                st.markdown(
                    "- **Componente metabólico acidificante:** investigar hipoperfusión/shock y lactato, diarrea o pérdida de bicarbonato, cetoacidosis, enfermedad renal, tóxicos y cloro alto. Corrige la causa y la perfusión si están comprometidas; selecciona cristaloide según electrolitos y estado hemodinámico. Una solución rica en cloro puede contribuir a acidosis hiperclorémica.\n"
                    "- **Bicarbonato sódico:** no es tratamiento rutinario de la acidemia; puede causar hipernatremia, hipopotasemia, hipocalcemia, sobrecarga y generar CO₂. Considerarlo solo en situaciones graves seleccionadas bajo monitorización y protocolo veterinario."
                )
                gas_severe_metabolic_acidosis = gas_hco3 > 0 and (
                    gas_hco3 < 10 or (gas_ph > 0 and gas_ph < 6.9)
                ) and not gas_pH_alkalemia
                if gas_severe_metabolic_acidosis and gas_stabilized and not gas_co2_high:
                    gas_bicarb_mEq = max(0.0, 0.3 * (gas_bicarb_target - gas_hco3) * weight)
                    st.markdown("#### Pauta farmacológica de referencia: bicarbonato sódico")
                    st.warning(
                        "No existe una pauta de consenso universal. El MSD Veterinary Manual (manual clínico de referencia, no guía formal de consenso) describe considerar bicarbonato con cautela si persiste acidosis metabólica grave "
                        "(p. ej., HCO₃⁻ <10 mmol/L o pH <6,9) tras corregir perfusión y oxigenación. No se recomienda para acidosis por hipoperfusión antes de tratar la causa."
                    )
                    st.metric(
                        f"Cantidad teórica para objetivo {gas_bicarb_target:.0f} mmol/L",
                        f"{gas_bicarb_mEq:.1f} mEq",
                        f"0,3 × ({gas_bicarb_target:.0f} − {gas_hco3:.1f}) × {weight:.2f} kg",
                    )
                    st.markdown(
                        "**Administración orientativa:** bicarbonato sódico IV, calculado para una corrección parcial inicial a HCO₃⁻ 10–15 mmol/L; "
                        "la fuente recomienda administración cautelosa y control estrecho, pero no fija una velocidad universal. "
                        "No administrar como bolo rápido ni mezclar con calcio u otros fármacos sin comprobar compatibilidad."
                    )
                    st.caption(
                        "Repetir gasometría y controlar Na⁺, K⁺, calcio ionizado, ventilación/CO₂, estado de volumen y pH antes de considerar más. "
                        "La cifra es una estimación, no una orden de administración. Confirma concentración del producto y protocolo del hospital."
                    )
                elif gas_severe_metabolic_acidosis and gas_co2_high:
                    st.warning("Acidosis metabólica grave con pCO₂ elevado: no se calcula bicarbonato automáticamente porque la ventilación/retención de CO₂ puede empeorar la acidemia. Requiere valoración intensiva y corrección de la causa respiratoria y metabólica.")
                elif gas_severe_metabolic_acidosis:
                    st.info("Criterio de acidosis grave: el MSD describe considerar bicarbonato solo si la acidosis persiste después de corregir perfusión y oxigenación. Marca esa condición clínica y vuelve a interpretar para mostrar el cálculo orientativo.")
            if gas_pH_alkalemia or gas_hco3_high_flag:
                st.markdown(
                    "- **Componente metabólico alcalinizante:** buscar vómitos/aspiración gástrica, diuréticos, hipocloremia e hipopotasemia; revisar y corregir pérdidas, cloro, potasio y volumen solo si el paciente lo requiere. En alcalosis hipoclorémica sensible a cloro, NaCl 0,9% puede ser apropiado con reevaluación; considerar cardiopatía/nefropatía y vigilar cloro para evitar exceso.\n"
                    "- Revisa alcalosis por contracción, administración de bicarbonato/citrato y causas endocrinas o renales si persiste; no se recomienda un fármaco corrector universal."
                )
                if gas_refractory_alkalosis:
                    st.markdown("#### Opciones farmacológicas para casos refractarios")
                    st.markdown(
                        "- **Acetazolamida:** la revisión veterinaria de 2026 la contempla en casos resistentes seleccionados, como alternativa para aumentar la excreción de bicarbonato. Puede agravar hipovolemia, hipopotasemia o acidosis; comprobar función renal, cloro, potasio y estado de volumen, y seguir gases/electrolitos.\n"
                        "- **Espironolactona:** considerar únicamente si se identifica un mecanismo mineralocorticoide/cloruro-resistente y dentro del tratamiento de la causa. Vigilar potasio y función renal."
                    )
                    st.info(
                        "La fuente de alcalosis citada no establece dosis veterinarias ni una pauta universal para estos fármacos; por eso esta app no calcula mg/kg. "
                        "La revisión de 2026 es una revisión clínica, no una guía formal de consenso: contempla acetazolamida en casos resistentes seleccionados y espironolactona cuando hay una causa mineralocorticoide/cloruro-resistente. No extrapolar dosis de cardiología."
                    )
            if gas_co2_high or gas_co2_low:
                st.markdown(
                    "- **Componente respiratorio:** evalúa ventilación, vía aérea, dolor/sedación, enfermedad pulmonar, perfusión y oxigenación. Trata la causa; el soporte ventilatorio se decide por evaluación clínica. El pO₂ venoso no sirve para valorar oxigenación arterial."
                )
            if gas_ag is not None and gas_ag_upper > 0 and gas_ag > gas_ag_upper:
                st.markdown("- **AG por encima del límite local:** prioriza búsqueda de lactato, cetonas, uremia y tóxicos; interpreta junto a albúmina, electrolitos, brecha delta si el centro la utiliza y evolución seriada.")
            st.caption("La compensación no se cuantifica aquí con una fórmula humana extrapolada: comprueba la respuesta esperada con un protocolo veterinario validado y considera trastornos mixtos.")

            if gas_ph > 0 and (gas_ph < 7.10 or gas_ph > 7.60):
                st.error("pH marcadamente anormal: requiere valoración veterinaria urgente, confirmación de la muestra y monitorización; el número por sí solo no determina un tratamiento.")
            elif gas_ph > 0 and (gas_ph < 7.20 or gas_ph > 7.50):
                st.warning("Alteración importante del pH: correlaciona de inmediato con estado clínico, causa, electrolitos y tendencia; considera monitorización intensiva según el paciente.")

            with st.expander("Fuentes y límites de interpretación"):
                st.markdown(
                    "- [IDEXX VetStat — guía oficial del operador](https://www.idexx.com/files/vetstat-operators-guide-en.pdf): intervalos por especie y muestra; AG calculado con K⁺; no asigna intervalos de referencia universales a los parámetros calculados salvo HCO₃⁻.\n"
                    "- [AAHA 2024 — fluidoterapia en pacientes enfermos](https://www.aaha.org/resources/2024-aaha-fluid-therapy-guidelines-for--dogs-and-cats/section-5-fluid-therapy-in-ill-patients/): consideración del cloro y fluidoterapia individualizada.\n"
                    "- [MSD Veterinary Manual — monitorización del paciente crítico](https://www.msdvetmanual.com/emergency-medicine-and-critical-care/monitoring-the-critically-ill-small-animal/monitoring-the-critically-ill-small-animal-using-the-rule-of-20): evaluación ácido–base, AG y abordaje de hiperlactatemia.\n"
                    "- [Cardoso Rabelo & de Morais, 2026 — Quick Reference on Metabolic Alkalosis](https://doi.org/10.1016/j.cvsm.2025.09.023): revisión clínica veterinaria de alcalosis metabólica.\n"
                    "- [Clinical use of sodium bicarbonate in small animals (2025)](https://doi.org/10.1111/jsap.70174): cohorte clínica descriptiva; no establece una pauta universal.\n"
                    "- [Rabozzi & Oricco, JVIM (2025)](https://doi.org/10.1111/jvim.70099): ensayo aleatorizado multicéntrico en 46 perros con acidosis metabólica no láctica; estudió una solución H-SID preparada para el estudio frente a Ringer lactato. No es una fórmula comercial universal ni se extrapola a acidosis láctica/perfusión reversible.\n"
                    "- [MSD Veterinary Manual — evaluación respiratoria del paciente crítico](https://www.msdvetmanual.com/emergency-medicine-and-critical-care/monitoring-the-critically-ill-small-animal/monitoring-the-critically-ill-small-animal-using-the-rule-of-20): gasometría arterial para hipoxemia/hipercapnia y monitorización durante ventilación.\n"
                    "- [Today's Veterinary Practice — Practitioner’s Acid–Base Primer: Obtaining & Interpreting Blood Gases](https://todaysveterinarypractice.com/clinical-pathology/the-practitioners-acid-base-primer-obtaining-interpreting-blood-gases/): revisión educativa de indicaciones y diferencias entre muestras arteriales y venosas.\n"
                    "- [JVEC (2026) — perros con hiperlactatemia, 3.866 casos](https://doi.org/10.1111/vec.70148): estudio clínico retrospectivo.\n"
                    "- [Consenso JVEC (2026) — sepsis en perros y gatos](https://doi.org/10.1111/vec.70129): recomendaciones diferenciadas para perros y gatos sobre gases, electrolitos y lactato.\n"
                    "- [RECOVER (2024) — RCP en perros y gatos](https://doi.org/10.1111/vec.13391): consenso con recomendaciones GRADE para RCP/monitorización periparada.\n"
                    "- [JVEC (2025) — cetosis diabética canina/felina, 96 casos](https://doi.org/10.1111/vec.13447): estudio clínico retrospectivo con gases venosos.\n"
                    "- [JVMS (2015) — comparación de gases venosos centrales y arteriales](https://doi.org/10.1292/jvms.14-0503): estudio pequeño en perros y gatos."
                )
            st.caption("Los rangos IDEXX mostrados son puntos de partida publicados para VetStat y dependen de especie y muestra. Confirma los ajustes locales, el tipo de cassette, manejo preanalítico y método. Esta herramienta no sustituye gasometría seriada, exploración ni protocolos del hospital.")
