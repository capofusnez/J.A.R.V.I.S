plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// il numero di versione è lo stesso del programma per PC (versione.py)
val ver = Regex("""VERSIONE = "([0-9.]+)"""").find(file("../../versione.py").readText())!!.groupValues[1]
val n = ver.split(".").map { it.toInt() }

android {
    namespace = "it.capofusnez.ultron"
    compileSdk = 34
    defaultConfig {
        applicationId = "it.capofusnez.ultron"
        minSdk = 26
        targetSdk = 34
        versionCode = n[0] * 10000 + n[1] * 100 + n[2]
        versionName = ver
    }
    signingConfigs {
        // chiave personale dell'app: serve solo perché gli aggiornamenti si installino sopra la versione precedente
        create("rilascio") {
            storeFile = file("../ultron.jks")
            storePassword = "ultron-apk"
            keyAlias = "ultron"
            keyPassword = "ultron-apk"
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("rilascio")
        }
    }
    buildFeatures { buildConfig = true }
    lint {
        abortOnError = false
        checkReleaseBuilds = false
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    // la pagina di Ultron è la stessa cartella web/ del programma per PC
    sourceSets["main"].assets.srcDirs("../../web")
}

dependencies {
    // riconoscimento della parola di risveglio, offline (il modello italiano si scarica al primo avvio)
    implementation("com.alphacephei:vosk-android:0.3.47")
    implementation("net.java.dev.jna:jna:5.13.0@aar")
}
