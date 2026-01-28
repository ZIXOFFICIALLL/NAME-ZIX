from flask import Flask, request, jsonify
import requests
import data_pb2
import time
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
import json

app = Flask(__name__)

# Encryption keys
key = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
iv = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])

# API لجلب JWT
jwt_api = "https://masry-jwt.vercel.app/get"

# Endpoint الرسمي لتغيير الاسم
url = "https://loginbp.ggblueshark.com/MajorModifyNickname"
freefire_version = "OB52"

# إضافة logging للتصحيح
import logging
logging.basicConfig(level=logging.DEBUG)

@app.route("/name", methods=["GET"])
def change_name():
    uid = request.args.get("uid")
    password = request.args.get("password")
    new_name = request.args.get("name")

    if not uid or not password or not new_name:
        return jsonify({"error": "uid, password, and name are required"}), 400

    # 1️⃣ نجيب JWT من API الخارجي
    try:
        jwt_response = requests.get(f"{jwt_api}?uid={uid}&password={password}")
        
        # طباعة الرد الخام للتصحيح
        print(f"JWT API Response Status: {jwt_response.status_code}")
        print(f"JWT API Response Content: {jwt_response.text}")
        
        jwt_data = jwt_response.json()

        # التعديل هنا: استخدام "token" بدلاً من "jwt_token"
        if "status" not in jwt_data or jwt_data["status"] != "success":
            error_msg = jwt_data.get("error", "Unknown error from JWT API")
            return jsonify({
                "error": "Failed to get JWT", 
                "details": error_msg,
                "full_response": jwt_data
            }), 400

        # استخراج التوكن الصحيح - يوجد مفتاح "token" وليس "jwt_token"
        if "token" in jwt_data:
            jwt_token = jwt_data["token"]
        elif "access_token" in jwt_data.get("garena_tokens", {}):
            jwt_token = jwt_data["garena_tokens"]["access_token"]
        elif "access_token" in jwt_data:
            jwt_token = jwt_data["access_token"]
        else:
            return jsonify({
                "error": "No token found in response",
                "available_keys": list(jwt_data.keys()),
                "response": jwt_data
            }), 400

        print(f"Extracted Token: {jwt_token[:50]}...")  # طباعة جزء من التوكن للتحقق

    except Exception as e:
        print(f"JWT API Error: {str(e)}")
        return jsonify({"error": f"JWT API Error: {str(e)}"}), 500

    # 2️⃣ نحضّر protobuf
    try:
        msg = data_pb2.Message()
        msg.data = new_name.encode("utf-8")
        msg.timestamp = int(time.time() * 1000)
        
        payload = msg.SerializeToString()
        print(f"Protobuf payload size: {len(payload)} bytes")
    except Exception as e:
        print(f"Protobuf Error: {str(e)}")
        return jsonify({"error": f"Protobuf Error: {str(e)}"}), 500

    # 3️⃣ تشفير البيانات
    try:
        cipher = AES.new(key, AES.MODE_CBC, iv)
        encrypted_payload = cipher.encrypt(pad(payload, AES.block_size))
        print(f"Encrypted payload size: {len(encrypted_payload)} bytes")
    except Exception as e:
        print(f"Encryption Error: {str(e)}")
        return jsonify({"error": f"Encryption Error: {str(e)}"}), 500

    headers = {
        "Expect": "100-continue",
        "Authorization": f"Bearer {jwt_token}",
        "X-Unity-Version": "2018.4.11f1",
        "X-GA": "v1 1",
        "ReleaseVersion": freefire_version,
        "Content-Type": "application/octet-stream",
        "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 11; SM-A305F Build/RP1A.200720.012)",
        "Connection": "Keep-Alive",
        "Accept-Encoding": "gzip",
        # إضافة رأسيات إضافية قد تكون مطلوبة
        "X-Device-Id": "c5f1c3a7-1234-5678-9abc-def012345678",
        "X-Device-Model": "SM-A305F",
        "X-Operating-System": "Android",
        "X-Operating-System-Version": "11",
        "X-Request-ID": str(int(time.time() * 1000)),
    }

    # 4️⃣ إرسال الطلب إلى Garena
    try:
        print(f"Sending request to: {url}")
        print(f"Headers: {json.dumps(headers, indent=2)}")
        print(f"Payload (first 50 bytes hex): {encrypted_payload[:50].hex()}...")
        
        # إرسال الطلب مع timeout
        response = requests.post(
            url, 
            data=encrypted_payload, 
            headers=headers,
            timeout=30,
            verify=False  # مؤقتاً للتصحيح
        )

        print(f"Response Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Text (first 500 chars): {response.text[:500]}")
        
        status = "success" if response.status_code == 200 else "failed"

        # محاولة فك تشفير الرد إذا كان مشفراً
        response_data = response.content
        try:
            # محاولة فك التشفير إذا كان الرد مشفراً
            if response_data:
                cipher_decrypt = AES.new(key, AES.MODE_CBC, iv)
                decrypted = cipher_decrypt.decrypt(response_data)
                decrypted_text = decrypted.decode('utf-8', errors='ignore')
                print(f"Decrypted response: {decrypted_text}")
        except:
            pass

        return jsonify({
            "credit": "@XiZYELFI",
            "jwt_status": jwt_data.get("status", "unknown"),
            "status": status,
            "status_code": response.status_code,
            "response_headers": dict(response.headers),
            "response_hex": response.content.hex()[:100] + "..." if response.content else "",
            "response_text": response.text[:500] if response.text else "",
            "request_details": {
                "url": url,
                "headers_sent": headers,
                "payload_size": len(encrypted_payload)
            }
        })
    except requests.exceptions.Timeout:
        print("Request timeout")
        return jsonify({"error": "Request timeout to Garena server"}), 504
    except Exception as e:
        print(f"Request Error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/test", methods=["GET"])
def test_endpoint():
    """نقطة نهاية للاختبار فقط"""
    return jsonify({
        "status": "ok",
        "message": "Server is running",
        "endpoints": {
            "/name": "GET - Change nickname (requires uid, password, name)",
            "/test": "GET - Test endpoint"
        }
    })


if __name__ == "__main__":
    # إضافة تحذير لـ SSL verification
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    
    app.run(host="0.0.0.0", port=5000, debug=True)