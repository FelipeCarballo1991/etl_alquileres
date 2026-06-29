"""
Test de conexión con Databricks
Ejecutar: python test_conexion.py
"""
import os
import requests
import pandas as pd
from datetime import datetime
from dotenv import load_dotenv
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Cargar variables de entorno
load_dotenv()

DATABRICKS_HOST = os.getenv('DATABRICKS_HOST')
DATABRICKS_TOKEN = os.getenv('DATABRICKS_TOKEN')
VOLUME_PATH = os.getenv('VOLUME_PATH')

def test_connection():
    """Prueba subir un archivo pequeño"""
    
    print("🔄 Probando conexión con Databricks...")
    print(f"📍 Host: {DATABRICKS_HOST}")
    print(f"📁 Volume: {VOLUME_PATH}")
    print()
    
    # CSV de prueba
    test_data = pd.DataFrame({
        'test': ['conexion_ok'],
        'timestamp': [datetime.now()]
    })
    
    filename = "test_conexion.csv"
    test_data.to_csv(filename, index=False)
    
    # Upload
    url = f"{DATABRICKS_HOST}/api/2.0/fs/files{VOLUME_PATH}/{filename}"
    headers = {"Authorization": f"Bearer {DATABRICKS_TOKEN}"}
    
    try:
        with open(filename, 'rb') as f:
            response = requests.put(url, headers=headers, data=f, verify=False)
        
        print(f"📡 Status Code: {response.status_code}")
        
        # ✅ CORRECCIÓN: Aceptar 200 Y 204 como éxito
        if response.status_code == 200:
            print("✅ CONEXIÓN EXITOSA (200 OK)")
            print(f"📁 Archivo subido a: {VOLUME_PATH}/{filename}")
        elif response.status_code == 204:
            print("✅ CONEXIÓN EXITOSA (204 No Content)")
            print(f"📁 Archivo subido a: {VOLUME_PATH}/{filename}")
            print()
            print("ℹ️  Nota: 204 es NORMAL - significa que el archivo se subió")
            print("   correctamente pero sin respuesta adicional.")
        else:
            print(f"❌ ERROR: {response.status_code}")
            print(f"Respuesta: {response.text}")
    
    except Exception as e:
        print(f"❌ ERROR: {e}")
    
    finally:
        # Limpiar archivo local
        if os.path.exists(filename):
            os.remove(filename)

if __name__ == "__main__":
    test_connection()