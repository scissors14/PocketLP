@echo off
rem Builds the Pocket LP beta WebView APK. Toolchain lives in C:\android-build (not in git).
set "TOOLS=C:\android-build"
set "JDK=%TOOLS%\jdk\jdk-17.0.21.1+2"
set "SDK=%TOOLS%\sdk"
set "BT=%SDK%\build-tools\34.0.0"
set "AJ=%SDK%\platforms\android-34\android.jar"
set "P=%~dp0"
set "JAVA_HOME=%JDK%"
set "PATH=%JDK%\bin;%PATH%"
cd /d "%P%"
if exist build rmdir /s /q build
mkdir build\gen build\classes build\dex
"%BT%\aapt2.exe" compile --dir res -o build\res.zip || goto :err
"%BT%\aapt2.exe" link -o build\base.apk -I "%AJ%" --manifest AndroidManifest.xml -R build\res.zip --java build\gen -A assets || goto :err
javac -source 11 -target 11 -classpath "%AJ%" -d build\classes src\com\pocketlp\beta\MainActivity.java build\gen\com\pocketlp\beta\R.java || goto :err
call "%BT%\d8.bat" --lib "%AJ%" --output build\dex build\classes\com\pocketlp\beta\*.class || goto :err
python adddex.py build\base.apk build\dex\classes.dex build\unsigned.apk || goto :err
"%BT%\zipalign.exe" -f 4 build\unsigned.apk build\aligned.apk || goto :err
if not exist debug.keystore "%JDK%\bin\keytool.exe" -genkeypair -keystore debug.keystore -storepass android -keypass android -alias androiddebugkey -dname "CN=Android Debug,O=Android,C=US" -keyalg RSA -keysize 2048 -validity 10000 || goto :err
call "%BT%\apksigner.bat" sign --ks debug.keystore --ks-pass pass:android --key-pass pass:android --out "%P%PocketLP-beta.apk" build\aligned.apk || goto :err
call "%BT%\apksigner.bat" verify --print-certs "%P%PocketLP-beta.apk" || goto :err
echo BUILD_OK
goto :eof
:err
echo BUILD_FAILED
exit /b 1
