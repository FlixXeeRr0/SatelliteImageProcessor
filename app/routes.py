# Este archivo define las rutas (endpoints) de tu aplicacion usando un Blueprint.

from flask import Blueprint, request, jsonify, send_file
from werkzeug.utils import secure_filename
import os
from app.processors.indices import SatelliteIndicesProcessor
from app.utils.validators import allowed_file
from config import Config

bp = Blueprint('main', __name__)

# Endpoint para verificar que la API está funcionando
@bp.route('/health', methods=['GET'])
def health_check():
    return jsonify({
        'status': 'ok',
        'message': 'Satellite API is running'
    }), 200

# Endpoint principal para procesar imágenes satelitales
# Params:
#   file: Imagen satelital (multipart/form-data)
#   indices: Lista de indices a calcular (opcional, default: todos)
#   band_config: Configuracion de bandas (opcional)    
# Return:
#   JSON con rutas de imágenes generadas y estadisticas
@bp.route('/process', methods=['POST'])
def process_image():
    try:
        if 'file' not in request.files:
            return jsonify({
                'error': 'No file provided',
                'message': 'Please upload a file in the "file" field'
            }), 400
        
        file = request.files['file']
        
        # Verifica que el archivo tenga nombre
        if file.filename == '':
            return jsonify({
                'error': 'Empty filename',
                'message': 'The uploaded file has no name'
            }), 400
        
        # Verifica la extension del archivo
        if not allowed_file(file.filename):
            return jsonify({
                'error': 'Invalid file type',
                'message': f'Allowed types: {Config.ALLOWED_EXTENSIONS}'
            }), 400
        
        # Guardar archivo
        filename = secure_filename(file.filename)
        filepath = os.path.join(Config.UPLOAD_FOLDER, filename)
        file.save(filepath)
        
        # Obtener configuracion de bandas si se proporciona
        band_config = None
        if request.form.get('band_config'):
            import json
            band_config = json.loads(request.form.get('band_config'))
        
        # Procesar imagen
        processor = SatelliteIndicesProcessor(filepath)
        results = processor.process_all_indices(Config.OUTPUT_FOLDER, band_config)
        
        # Preparar respuesta
        response = {
            'status': 'success',
            'message': 'Image processed successfully',
            'original_filename': filename,
            'results': results
        }
        
        # Limpiar archivo subido (Comentar si se quiere almacenar el archivo)
        os.remove(filepath)
        
        return jsonify(response), 200
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500

# Endpoint para descargar las imágenes generadas
# Params:
#   index_type: Tipo de indice (ndvi, ndwi, msi)
#   filename: Nombre del archivo
@bp.route('/download/<index_type>/<filename>', methods=['GET'])
def download_result(index_type, filename):
    try:
        file_path = os.path.join(Config.OUTPUT_FOLDER, filename)
        
        if not os.path.exists(file_path):
            return jsonify({
                'error': 'File not found',
                'message': f'The file {filename} does not exist'
            }), 404
        
        return send_file(file_path, mimetype='image/png')
        
    except Exception as e:
        return jsonify({
            'error': 'Download failed',
            'message': str(e)
        }), 500

# Endpoint que lista los indices disponibles y su descripcion
@bp.route('/indices', methods=['GET'])
def get_available_indices():
    indices_info = {
        'ndvi': {
            'name': 'NDVI',
            'full_name': 'Normalized Difference Vegetation Index',
            'description': 'Indica la salud y vigor de la vegetacion',
            'required_bands': '3 bands (B2: Azul (490 nm), B3: Verde (560 nm), B4: Rojo (665 nm))',
            'range': [-1, 1],
            'interpretation': {
                'negative': 'Agua, nubes, nieve',
                '0-0.2': 'Suelo desnudo, rocas',
                '0.2-0.5': 'Vegetacion escasa o estresada',
                '0.5-0.8': 'Vegetacion saludable',
                '0.8-1': 'Vegetacion muy densa y saludable'
            }
        },
        'ndwi': {
            'name': 'NDWI',
            'full_name': 'Normalized Difference Water Index',
            'description': 'Detecta contenido de agua en la vegetacion',
            'required_bands': '5 bands (B2: Azul, B3: Verde, B4: Rojo, B8: Infrarrojo cercano (NIR), B11: Infrarrojo de onda corta 1 (SWIR 1), B12: Infrarrojo de onda corta 2 (SWIR 2))',
            'range': [-1, 1],
            'interpretation': {
                'low': 'Estres hidrico severo',
                'medium': 'Estres hidrico moderado',
                'high': 'Buena disponibilidad de agua'
            }
        },
        'msi': {
            'name': 'MSI',
            'full_name': 'Moisture Stress Index',
            'description': 'Indicador de estres hidrico en cultivos',
            'required_bands': '5 bands (B2: Azul, B3: Verde, B4: Rojo, B8: Infrarrojo cercano (NIR), B11: Infrarrojo de onda corta 1 (SWIR 1), B12: Infrarrojo de onda corta 2 (SWIR 2))',
            'range': [0, 3],
            'interpretation': {
                'low': 'Sin estres hidrico',
                'medium': 'Estres moderado',
                'high': 'Estres hidrico severo'
            }
        }
    }
    
    return jsonify({
        'status': 'success',
        'available_indices': indices_info
    }), 200