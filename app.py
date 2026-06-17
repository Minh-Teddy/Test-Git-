from flask import Flask, render_template, request, redirect, url_for, send_file, flash, jsonify
import os
import json
import hashlib
import io
import zipfile
from datetime import datetime
from pathlib import Path
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.backends import default_backend
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
from PIL import Image

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this'
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024

BASE_DIR = Path(__file__).parent
KEYS_DIR = BASE_DIR / 'keys'
UPLOADS_DIR = BASE_DIR / 'uploads'
SIGNATURES_DIR = BASE_DIR / 'signatures'
TEMP_DIR = BASE_DIR / 'temp'

for dir_path in [KEYS_DIR, UPLOADS_DIR, SIGNATURES_DIR, TEMP_DIR]:
    dir_path.mkdir(exist_ok=True)

# ===================== KEY MANAGER =====================
class KeyManager:
    @staticmethod
    def create_key(key_name, owner_name, signature_image):
        key_id = key_name.replace(' ', '_')
        key_dir = KEYS_DIR / key_id
        if key_dir.exists(): return None, "Khóa đã tồn tại"
        key_dir.mkdir()
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048, backend=default_backend())
        public_key = private_key.public_key()
        private_pem = private_key.private_bytes(encoding=serialization.Encoding.PEM, format=serialization.PrivateFormat.PKCS8, encryption_algorithm=serialization.NoEncryption())
        (key_dir / 'private_key.pem').write_bytes(private_pem)
        public_pem = public_key.public_bytes(encoding=serialization.Encoding.PEM, format=serialization.PublicFormat.SubjectPublicKeyInfo)
        (key_dir / 'public_key.pem').write_bytes(public_pem)
        metadata = {'key_name': key_name, 'owner_name': owner_name, 'created_at': datetime.now().isoformat(), 'has_signature': True}
        sig_path = key_dir / 'signature.png'
        signature_image.save(sig_path)
        (key_dir / 'metadata.json').write_text(json.dumps(metadata, ensure_ascii=False), encoding='utf-8')
        return key_id, None
    @staticmethod
    def list_keys():
        keys = []
        for key_dir in KEYS_DIR.iterdir():
            if key_dir.is_dir():
                metadata_file = key_dir / 'metadata.json'
                if metadata_file.exists():
                    try:
                        metadata = json.loads(metadata_file.read_text(encoding='utf-8'))
                        metadata['key_id'] = key_dir.name
                        keys.append(metadata)
                    except: pass
        return keys
    @staticmethod
    def get_key(key_id):
        key_dir = KEYS_DIR / key_id
        if not key_dir.exists(): return None
        metadata = json.loads((key_dir / 'metadata.json').read_text(encoding='utf-8'))
        metadata['key_id'] = key_id
        return metadata
    @staticmethod
    def update_key(key_id, owner_name=None, signature_image=None):
        key_dir = KEYS_DIR / key_id
        if not key_dir.exists(): return False
        metadata = json.loads((key_dir / 'metadata.json').read_text(encoding='utf-8'))
        if owner_name: metadata['owner_name'] = owner_name
        if signature_image:
            sig_path = key_dir / 'signature.png'
            signature_image.save(sig_path)
            metadata['has_signature'] = True
        (key_dir / 'metadata.json').write_text(json.dumps(metadata, ensure_ascii=False), encoding='utf-8')
        return True
    @staticmethod
    def delete_key(key_id):
        key_dir = KEYS_DIR / key_id
        if key_dir.exists():
            import shutil
            shutil.rmtree(key_dir)
            return True
        return False
    @staticmethod
    def load_private_key(key_id):
        key_path = KEYS_DIR / key_id / 'private_key.pem'
        if not key_path.exists(): return None
        try: return serialization.load_pem_private_key(key_path.read_bytes(), password=None, backend=default_backend())
        except: return None
    @staticmethod
    def load_public_key(key_id):
        key_path = KEYS_DIR / key_id / 'public_key.pem'
        if not key_path.exists(): return None
        try: return serialization.load_pem_public_key(key_path.read_bytes(), backend=default_backend())
        except: return None

class CryptoEngine:
    @staticmethod
    def compute_md5(file_bytes): return hashlib.sha256(file_bytes).hexdigest()
    @staticmethod
    def sign_hash(hash_hex, private_key):
        hash_bytes = bytes.fromhex(hash_hex)
        return private_key.sign(hash_bytes, padding.PKCS1v15(), hashes.SHA256()).hex()
    @staticmethod
    def verify_signature(hash_hex, signature_hex, public_key):
        try:
            hash_bytes = bytes.fromhex(hash_hex)
            signature_bytes = bytes.fromhex(signature_hex)
            public_key.verify(signature_bytes, hash_bytes, padding.PKCS1v15(), hashes.SHA256())
            return True
        except: return False

# ===================== PDF PROCESSOR =====================
class PDFProcessor:
    @staticmethod
    def create_signature_stamp_on_page(owner_name, timestamp, page_width, page_height, center_x, center_y, width, height, signature_image_path=None):
        buffer = io.BytesIO()
        c = canvas.Canvas(buffer, pagesize=(page_width, page_height))
        
        rect_w = width
        rect_h = height
        x = center_x - (rect_w / 2)
        y = center_y - (rect_h / 2)
        
        c.setStrokeColorRGB(0, 0, 0.5)
        c.setFillColorRGB(1, 1, 1, alpha=0.9) 
        c.setLineWidth(1.5) # Viền mỏng lại chút cho đẹp
        c.rect(x, y, rect_w, rect_h, stroke=1, fill=1)
        
        text_area_w = rect_w * 0.58 
        
        line1 = "DIGITALLY SIGNED"
        line2 = f"By: {owner_name}"
        line3 = f"Time: {timestamp}"
        longest_line = max(line1, line2, line3, key=len)
 
        font_size_by_width = text_area_w / (len(longest_line) * 0.55)

        font_size_by_height = rect_h / 5.0

        font_size = min(font_size_by_width, font_size_by_height)

        if font_size < 4: font_size = 4
        if font_size > 14: font_size = 14
        
        line_spacing = font_size * 1.2

        c.setFillColorRGB(0, 0, 0)
        text_start_x = x + (rect_w * 0.02)
 
        total_text_height = line_spacing * 2 + font_size 
        text_start_y = y + (rect_h / 2) + (total_text_height / 2) - font_size
        
        c.setFont("Helvetica-Bold", font_size)
        c.drawString(text_start_x, text_start_y, line1)
        
        c.setFont("Helvetica", font_size)
        c.drawString(text_start_x, text_start_y - line_spacing, line2)
        
        c.setFont("Helvetica", font_size * 0.85) 
        c.drawString(text_start_x, text_start_y - (line_spacing * 2), line3)

        if signature_image_path and os.path.exists(signature_image_path):
            try:
                img_reader = ImageReader(signature_image_path)

                allowed_w = rect_w * 0.38
                allowed_h = rect_h * 0.8

                iw, ih = img_reader.getSize()
                aspect = ih / float(iw)

                draw_w = allowed_w
                draw_h = draw_w * aspect

                if draw_h > allowed_h:
                    draw_h = allowed_h
                    draw_w = draw_h / aspect

                center_img_x = x + (rect_w * 0.8) 
                center_img_y = y + (rect_h / 2)
                
                c.drawImage(img_reader, center_img_x - (draw_w/2), center_img_y - (draw_h/2), width=draw_w, height=draw_h, mask='auto')
            except Exception as e: print(f"Lỗi vẽ ảnh: {e}")
        
        c.save()
        buffer.seek(0)
        return buffer
    
    @staticmethod
    def sign_pdf(pdf_bytes, key_id, x=None, y=None, w=200, h=80, page_num=1, mode='specific'):
        try:
            private_key = KeyManager.load_private_key(key_id)
            metadata = KeyManager.get_key(key_id)
            if not private_key or not metadata: return None, "Không tìm thấy khóa"
            
            sig_image_path = None
            if metadata.get('has_signature'):
                sig_image_path = str(KEYS_DIR / key_id / 'signature.png')

            pdf_hash = CryptoEngine.compute_md5(pdf_bytes)
            signature = CryptoEngine.sign_hash(pdf_hash, private_key)
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            original_pdf = PdfReader(io.BytesIO(pdf_bytes))
            output = PdfWriter()

            for i, page in enumerate(original_pdf.pages):
                output.add_page(page)
                should_sign = False
                if mode == 'specific' and i == (page_num - 1): should_sign = True
                elif mode == 'first' and i == 0: should_sign = True
                elif mode == 'last' and i == (len(original_pdf.pages) - 1): should_sign = True
                elif mode == 'all': should_sign = True
                
                if should_sign:
                    try:
                        current_output_page = output.pages[-1]
                        page_width = float(current_output_page.mediabox.width)
                        page_height = float(current_output_page.mediabox.height)
                        if mode != 'specific':
                            current_x = page_width - 130 
                            current_y = 70
                        else:
                            current_x = x
                            current_y = y

                        stamp_buffer = PDFProcessor.create_signature_stamp_on_page(
                            metadata['owner_name'], timestamp, page_width, page_height,
                            current_x, current_y, w, h, sig_image_path
                        )
                        stamp_pdf = PdfReader(stamp_buffer)
                        current_output_page.merge_page(stamp_pdf.pages[0]) 
                    except Exception as e: print(f"Lỗi ký trang {i}: {e}")
            
            output.add_metadata({
                '/RSA_Signature': signature, '/MD5_Hash': pdf_hash,
                '/Signer': metadata['owner_name'], '/SignTime': timestamp, '/KeyID': key_id
            })
            result_buffer = io.BytesIO()
            output.write(result_buffer)
            result_buffer.seek(0)
            return result_buffer.getvalue(), None
            
        except Exception as e: return None, str(e)

    @staticmethod
    def verify_pdf(pdf_bytes, public_key_obj):
        try:
            pdf = PdfReader(io.BytesIO(pdf_bytes))
            metadata = pdf.metadata
            if not metadata or '/RSA_Signature' not in metadata: return False, "Không tìm thấy chữ ký số"
            stored_signature = metadata['/RSA_Signature']
            stored_hash = metadata['/MD5_Hash']
            signer = metadata.get('/Signer', 'Unknown')
            sign_time = metadata.get('/SignTime', 'Unknown')
            if not public_key_obj: return False, "Khóa công khai không hợp lệ"
            is_valid = CryptoEngine.verify_signature(stored_hash, stored_signature, public_key_obj)
            if is_valid: return True, f"✅ CHỮ KÝ HỢP LỆ!\n- Người ký: {signer}\n- Thời gian: {sign_time}"
            else: return False, "❌ CHỮ KÝ KHÔNG HỢP LỆ"
        except Exception as e: return False, str(e)

@app.route('/')
def index(): return redirect(url_for('manage_keys'))

@app.route('/keys')
def manage_keys(): return render_template('keys.html', keys=KeyManager.list_keys())

@app.route('/api/key_content/<key_id>')
def get_key_content(key_id):
    try:
        key_path = KEYS_DIR / key_id / 'public_key.pem'
        return jsonify({'success': True, 'content': key_path.read_text(encoding='utf-8')})
    except: return jsonify({'success': False, 'message': 'Lỗi'})

@app.route('/keys/<key_id>/image')
def get_key_image(key_id):
    image_path = KEYS_DIR / key_id / 'signature.png'
    if image_path.exists(): return send_file(image_path, mimetype='image/png')
    else: return "", 404

@app.route('/keys/create', methods=['POST'])
def create_key():
    key_name = request.form.get('key_name')
    owner_name = request.form.get('owner_name')
    sig_file = request.files.get('signature_image')
    if not sig_file or not sig_file.filename:
        flash('Vui lòng tải lên ảnh chữ ký (Bắt buộc)!', 'error')
        return redirect(url_for('manage_keys'))
    sig_img = Image.open(sig_file)
    key_id, error = KeyManager.create_key(key_name, owner_name, sig_img)
    if error: flash(error, 'error')
    else: flash('Tạo khóa thành công!', 'success')
    return redirect(url_for('manage_keys'))

@app.route('/keys/<key_id>/update', methods=['POST'])
def update_key(key_id):
    owner_name = request.form.get('owner_name')
    sig_file = request.files.get('signature_image')
    sig_img = Image.open(sig_file) if sig_file and sig_file.filename else None
    if KeyManager.update_key(key_id, owner_name, sig_img): flash('Cập nhật thành công!', 'success')
    else: flash('Lỗi', 'error')
    return redirect(url_for('manage_keys'))

@app.route('/keys/<key_id>/delete', methods=['POST'])
def delete_key(key_id):
    KeyManager.delete_key(key_id)
    flash('Đã xóa khóa!', 'success')
    return redirect(url_for('manage_keys'))

@app.route('/sign')
def sign_page(): return render_template('sign.html', keys=KeyManager.list_keys())

@app.route('/sign/single', methods=['POST'])
def sign_single():
    pdf_file = request.files.get('pdf_file')
    key_id = request.form.get('key_id')
    try: 
        x, y, page_num = int(request.form.get('x', 50)), int(request.form.get('y', 50)), int(request.form.get('page', 1))
        w, h = int(request.form.get('w', 200)), int(request.form.get('h', 80))
    except: x, y, page_num, w, h = 50, 50, 1, 200, 80

    if not pdf_file or not key_id:
        flash('Thiếu thông tin', 'error')
        return redirect(url_for('sign_page'))
    
    pdf_file.seek(0)
    result_bytes, error = PDFProcessor.sign_pdf(pdf_file.read(), key_id, x, y, w, h, page_num, 'specific')
    if error:
        flash(error, 'error')
        return redirect(url_for('sign_page'))
    return send_file(io.BytesIO(result_bytes), as_attachment=True, download_name=f"signed_{pdf_file.filename}", mimetype='application/pdf')

@app.route('/sign/batch', methods=['POST'])
def sign_batch():
    pdf_files = request.files.getlist('pdf_files')
    key_id = request.form.get('key_id')
    try: file_configs = json.loads(request.form.get('file_configs', '{}'))
    except: file_configs = {}

    if not pdf_files or not key_id:
        flash('Thiếu thông tin', 'error')
        return redirect(url_for('sign_page'))
    
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        for index, pdf_file in enumerate(pdf_files):
            pdf_file.seek(0)
            config = file_configs.get(str(index))
            if config:
                w = int(config.get('w', 200))
                h = int(config.get('h', 80))
                res, err = PDFProcessor.sign_pdf(pdf_file.read(), key_id, int(config['x']), int(config['y']), w, h, int(config['page']), 'specific')
            else:
                res, err = PDFProcessor.sign_pdf(pdf_file.read(), key_id, mode='last')
            if not err: zip_file.writestr(f"signed_{pdf_file.filename}", res)

    zip_buffer.seek(0)
    return send_file(zip_buffer, as_attachment=True, download_name='signed_documents.zip', mimetype='application/zip')

@app.route('/verify')
def verify_page(): return render_template('verify.html', keys=KeyManager.list_keys())

@app.route('/verify/single', methods=['POST'])
def verify_single():
    pdf_file = request.files.get('pdf_file')
    key_id = request.form.get('key_id')
    if not pdf_file or not key_id:
        flash('Vui lòng chọn File và Khóa', 'error')
        return redirect(url_for('verify_page'))
    public_key_obj = KeyManager.load_public_key(key_id)
    if not public_key_obj:
        flash('Không tìm thấy khóa công khai này', 'error')
        return redirect(url_for('verify_page'))
    try:
        pdf_file.seek(0)
        is_valid, msg = PDFProcessor.verify_pdf(pdf_file.read(), public_key_obj)
        return render_template('verify_result.html', filename=pdf_file.filename, is_valid=is_valid, message=msg)
    except Exception as e:
        return render_template('verify_result.html', filename=pdf_file.filename, is_valid=False, message=str(e))

@app.route('/verify/batch', methods=['POST'])
def verify_batch():
    pdf_files = request.files.getlist('pdf_files')
    key_id = request.form.get('key_id')
    if not pdf_files or not key_id: return redirect(url_for('verify_page'))
    public_key_obj = KeyManager.load_public_key(key_id)
    if not public_key_obj:
        flash('Lỗi: Không tìm thấy khóa công khai này', 'error')
        return redirect(url_for('verify_page'))
    results = []
    for f in pdf_files:
        f.seek(0)
        v, m = PDFProcessor.verify_pdf(f.read(), public_key_obj)
        results.append({'filename': f.filename, 'is_valid': v, 'message': m})
    return render_template('verify_batch_result.html', results=results)

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=True, port=port)
