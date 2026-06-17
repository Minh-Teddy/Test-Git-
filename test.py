import io
import json
import hashlib
import sys
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw

from app import CryptoEngine, KeyManager, PDFProcessor, KEYS_DIR, SIGNATURES_DIR


TEXT_SIGNATURES_DIR = SIGNATURES_DIR / "text"

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


def create_default_signature_image(owner_name):
    image = Image.new("RGBA", (420, 140), (255, 255, 255, 0))
    draw = ImageDraw.Draw(image)
    draw.rectangle((10, 10, 410, 130), outline=(20, 60, 140, 255), width=3)
    draw.text((35, 48), owner_name, fill=(20, 60, 140, 255))
    return image


def list_keys():
    keys = KeyManager.list_keys()
    if not keys:
        print("Chua co khoa nao.")
        return []

    print("\nDanh sach khoa:")
    for index, key in enumerate(keys, start=1):
        print(f"{index}. {key['key_id']} - Chu so huu: {key.get('owner_name', 'Unknown')}")
    return keys


def choose_key():
    keys = list_keys()
    if not keys:
        return None

    try:
        choice = int(input("Chon so thu tu khoa: ").strip())
        if 1 <= choice <= len(keys):
            return keys[choice - 1]["key_id"]
    except ValueError:
        pass

    print("Lua chon khong hop le.")
    return None


def compute_sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_text_source():
    print("\nNguon van ban:")
    print("1. Nhap tu ban phim")
    print("2. Doc tu file .txt")
    choice = input("Nhap lua chon: ").strip()

    if choice == "1":
        text = input("Nhap van ban can xu ly: ")
        return text.encode("utf-8"), "keyboard_text", text

    if choice == "2":
        txt_path = Path(input("Nhap duong dan file .txt: ").strip().strip('"'))
        if not txt_path.exists() or txt_path.suffix.lower() != ".txt":
            print("File .txt khong ton tai hoac khong dung dinh dang.")
            return None, None, None

        data = txt_path.read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("utf-8", errors="replace")
        return data, txt_path.stem, text

    print("Lua chon khong hop le.")
    return None, None, None


def save_text_signature(source_name, key_id, sha256_hash, signature_hex):
    TEXT_SIGNATURES_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_source_name = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in source_name)
    signature_path = TEXT_SIGNATURES_DIR / f"{safe_source_name}_{key_id}_{timestamp}.sig.json"
    payload = {
        "algorithm": "SHA-256",
        "signature_algorithm": "RSA-PKCS1v15",
        "key_id": key_id,
        "sha256_hash": sha256_hash,
        "signature_hex": signature_hex,
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    signature_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return signature_path


def load_text_signature():
    signature_path = Path(input("Nhap duong dan file chu ky .sig.json: ").strip().strip('"'))
    if not signature_path.exists():
        print("Khong tim thay file chu ky.")
        return None, None

    try:
        payload = json.loads(signature_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        print("File chu ky khong dung dinh dang JSON.")
        return None, None

    if "signature_hex" not in payload:
        print("File chu ky thieu truong signature_hex.")
        return None, None

    return payload, signature_path


def create_key():
    print("\n=== Tao khoa RSA ===")
    key_name = input("Nhap ten khoa, vi du Key_Minh: ").strip()
    owner_name = input("Nhap ten chu so huu: ").strip()

    if not key_name or not owner_name:
        print("Ten khoa va ten chu so huu khong duoc de trong.")
        return

    signature_image = create_default_signature_image(owner_name)
    key_id, error = KeyManager.create_key(key_name, owner_name, signature_image)

    if error:
        print(f"Loi: {error}")
        return

    print(f"Da tao khoa thanh cong: {key_id}")
    print(f"Thu muc luu khoa: {KEYS_DIR / key_id}")


def show_public_key():
    print("\n=== Xem khoa cong khai ===")
    key_id = choose_key()
    if not key_id:
        return

    public_key_path = KEYS_DIR / key_id / "public_key.pem"
    if not public_key_path.exists():
        print("Khong tim thay file public_key.pem.")
        return

    print(f"\nNoi dung khoa cong khai cua {key_id}:")
    print(public_key_path.read_text(encoding="utf-8"))


def hash_text():
    print("\n=== Tao va hien thi ma bam SHA-256 ===")
    data, source_name, _ = read_text_source()
    if data is None:
        return

    sha256_hash = compute_sha256(data)
    print(f"\nNguon van ban: {source_name}")
    print(f"SHA-256: {sha256_hash}")


def sign_text():
    print("\n=== Ky van ban bang RSA + SHA-256 ===")
    key_id = choose_key()
    if not key_id:
        return

    private_key = KeyManager.load_private_key(key_id)
    if not private_key:
        print("Khong tai duoc khoa rieng tu.")
        return

    data, source_name, _ = read_text_source()
    if data is None:
        return

    sha256_hash = compute_sha256(data)
    signature_hex = CryptoEngine.sign_hash(sha256_hash, private_key)
    signature_path = save_text_signature(source_name, key_id, sha256_hash, signature_hex)

    print("\nDa ky van ban thanh cong.")
    print(f"SHA-256: {sha256_hash}")
    print(f"File chu ky da luu: {signature_path}")


def verify_text():
    print("\n=== Xac thuc van ban bang chu ky va khoa cong khai ===")
    key_id = choose_key()
    if not key_id:
        return

    public_key = KeyManager.load_public_key(key_id)
    if not public_key:
        print("Khong tai duoc khoa cong khai.")
        return

    data, source_name, _ = read_text_source()
    if data is None:
        return

    signature_payload, signature_path = load_text_signature()
    if not signature_payload:
        return

    current_hash = compute_sha256(data)
    signature_hex = signature_payload["signature_hex"]
    is_valid = CryptoEngine.verify_signature(current_hash, signature_hex, public_key)

    print("\nKet qua xac thuc:")
    print(f"Nguon van ban: {source_name}")
    print(f"File chu ky: {signature_path}")
    print(f"SHA-256 hien tai: {current_hash}")
    if signature_payload.get("sha256_hash"):
        print(f"SHA-256 trong file chu ky: {signature_payload['sha256_hash']}")
    print("HOP LE" if is_valid else "KHONG HOP LE")


def demo_modified_text():
    print("\n=== Demo van ban bi sua 1 ky tu ===")
    key_id = choose_key()
    if not key_id:
        return

    private_key = KeyManager.load_private_key(key_id)
    public_key = KeyManager.load_public_key(key_id)
    if not private_key or not public_key:
        print("Khong tai duoc cap khoa.")
        return

    data, source_name, text = read_text_source()
    if data is None:
        return
    if not text:
        print("Van ban rong, khong the demo sua 1 ky tu.")
        return

    original_hash = compute_sha256(data)
    signature_hex = CryptoEngine.sign_hash(original_hash, private_key)
    signature_path = save_text_signature(source_name, key_id, original_hash, signature_hex)

    replacement = "X" if text[0] != "X" else "Y"
    modified_text = replacement + text[1:]
    modified_data = modified_text.encode("utf-8")
    modified_hash = compute_sha256(modified_data)

    original_valid = CryptoEngine.verify_signature(original_hash, signature_hex, public_key)
    modified_valid = CryptoEngine.verify_signature(modified_hash, signature_hex, public_key)

    print("\nDa tao chu ky cho van ban goc.")
    print(f"File chu ky da luu: {signature_path}")
    print(f"SHA-256 van ban goc: {original_hash}")
    print(f"Ket qua van ban goc: {'HOP LE' if original_valid else 'KHONG HOP LE'}")
    print("\nSau khi sua ky tu dau tien:")
    print(f"Ky tu dau tien moi: {replacement}")
    print(f"SHA-256 van ban da sua: {modified_hash}")
    print(f"Ket qua van ban da sua: {'HOP LE' if modified_valid else 'KHONG HOP LE'}")


def delete_key():
    print("\n=== Xoa khoa ===")
    key_id = choose_key()
    if not key_id:
        return

    confirm = input(f"Ban co chac muon xoa khoa {key_id}? (y/N): ").strip().lower()
    if confirm != "y":
        print("Da huy xoa khoa.")
        return

    if KeyManager.delete_key(key_id):
        print("Da xoa khoa thanh cong.")
    else:
        print("Xoa khoa that bai.")


def sign_pdf():
    print("\n=== Chon khoa de ky PDF ===")
    key_id = choose_key()
    if not key_id:
        return

    pdf_path = Path(input("Nhap duong dan file PDF can ky: ").strip().strip('"'))
    if not pdf_path.exists() or pdf_path.suffix.lower() != ".pdf":
        print("File PDF khong ton tai hoac khong dung dinh dang.")
        return

    pdf_bytes = pdf_path.read_bytes()
    signed_bytes, error = PDFProcessor.sign_pdf(
        pdf_bytes,
        key_id,
        x=120,
        y=80,
        w=220,
        h=90,
        page_num=1,
        mode="specific",
    )

    if error:
        print(f"Loi ky file: {error}")
        return

    SIGNATURES_DIR.mkdir(exist_ok=True)
    output_path = SIGNATURES_DIR / f"signed_{pdf_path.name}"
    output_path.write_bytes(signed_bytes)
    print(f"Da ky file thanh cong: {output_path}")


def verify_pdf():
    print("\n=== Chon khoa de xac thuc PDF ===")
    key_id = choose_key()
    if not key_id:
        return

    public_key = KeyManager.load_public_key(key_id)
    if not public_key:
        print("Khong tai duoc khoa cong khai.")
        return

    pdf_path = Path(input("Nhap duong dan file PDF can xac thuc: ").strip().strip('"'))
    if not pdf_path.exists() or pdf_path.suffix.lower() != ".pdf":
        print("File PDF khong ton tai hoac khong dung dinh dang.")
        return

    is_valid, message = PDFProcessor.verify_pdf(pdf_path.read_bytes(), public_key)
    print("\nKet qua xac thuc:")
    print("HOP LE" if is_valid else "KHONG HOP LE")
    print(message)


def show_saved_key_files():
    print("\n=== Khoa rieng tu va khoa cong khai da luu ===")
    keys = list_keys()
    if not keys:
        return

    for key in keys:
        key_dir = KEYS_DIR / key["key_id"]
        private_key_path = key_dir / "private_key.pem"
        public_key_path = key_dir / "public_key.pem"
        print(f"\nKhoa: {key['key_id']}")
        print(f"- Khoa rieng tu: {private_key_path}")
        print(f"- Khoa cong khai: {public_key_path}")


def print_menu():
    print("\n==============================")
    print(" TEST CHUC NANG CHU KY SO RSA")
    print("==============================")
    print("1. Tao khoa RSA")
    print("2. Luu/xem vi tri khoa rieng tu va cong khai")
    print("3. Xem khoa cong khai")
    print("4. Xoa khoa")
    print("5. Chon khoa de ky PDF")
    print("6. Chon khoa de xac thuc PDF")
    print("7. Tao va hien thi ma bam SHA-256 cho van ban")
    print("8. Ky van ban nhap tu ban phim hoac file .txt")
    print("9. Xac thuc van ban bang chu ky va khoa cong khai")
    print("10. Demo van ban bi sua 1 ky tu")
    print("0. Thoat")


def main():
    actions = {
        "1": create_key,
        "2": show_saved_key_files,
        "3": show_public_key,
        "4": delete_key,
        "5": sign_pdf,
        "6": verify_pdf,
        "7": hash_text,
        "8": sign_text,
        "9": verify_text,
        "10": demo_modified_text,
    }

    while True:
        print_menu()
        choice = input("Nhap lua chon: ").strip()

        if choice == "0":
            print("Da thoat.")
            break

        action = actions.get(choice)
        if action:
            action()
        else:
            print("Lua chon khong hop le.")


if __name__ == "__main__":
    main()
