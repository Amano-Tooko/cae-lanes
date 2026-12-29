"""Build a non-distributable isolated AVD package. Never use the Beta signing identity."""
import os
from pathlib import Path
import secrets
from subprocess import run
from tempfile import TemporaryDirectory

if __name__ == '__main__':
    from assemble import package

    with TemporaryDirectory() as td:
        java = Path(os.environ['JAVA_HOME'])/'bin'
        key = Path(td)/'test.p12'
        os.environ.update(CAE_POCKET_KEYSTORE=str(key), CAE_POCKET_STOREPASS=secrets.token_hex(16))
        run([java/'keytool','-genkeypair','-keyalg','RSA','-keysize','2048',
             '-storetype','PKCS12','-keystore',key,'-alias','test','-validity','2',
             '-storepass:env','CAE_POCKET_STOREPASS','-dname','CN=Disposable Test'],check=True)
        package(test_only=True)
