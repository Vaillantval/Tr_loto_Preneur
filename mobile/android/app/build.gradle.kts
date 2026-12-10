import java.util.Properties

plugins {
    id("com.android.application")
    // Le plugin Flutter s'applique après les plugins Android et Kotlin.
    id("dev.flutter.flutter-gradle-plugin")
}

// Signature release : android/key.properties en local, variables d'environnement en CI.
// Aucun secret n'est versionné (voir mobile/README.md).
val keyProperties = Properties().apply {
    val file = rootProject.file("key.properties")
    if (file.exists()) file.inputStream().use { load(it) }
}
fun signingValue(key: String, env: String): String? =
    keyProperties.getProperty(key) ?: System.getenv(env)

val releaseStoreFile = signingValue("storeFile", "ANDROID_KEYSTORE_PATH")

android {
    namespace = "ht.transversal.lotopreneur"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        // Firebase (BoM 35, firebase_messaging 17) exige Android 7.0 (API 24).
        minSdk = maxOf(flutter.minSdkVersion, 24)
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    // resValue (nom de l'app par flavor) est désactivé par défaut depuis AGP 9.
    buildFeatures {
        resValues = true
    }

    // Un flavor par opérateur (marque blanche) : identifiant, nom, icône
    // (src/<flavor>/res) et google-services.json (src/<flavor>/).
    flavorDimensions += "operator"
    productFlavors {
        create("lotopreneur") {
            dimension = "operator"
            applicationId = "ht.transversal.lotopreneur"
            resValue("string", "app_name", "LotoPreneur")
        }
    }

    signingConfigs {
        if (releaseStoreFile != null) {
            create("release") {
                storeFile = file(releaseStoreFile)
                storePassword = signingValue("storePassword", "ANDROID_KEYSTORE_PASSWORD")
                keyAlias = signingValue("keyAlias", "ANDROID_KEY_ALIAS")
                keyPassword = signingValue("keyPassword", "ANDROID_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            // Sans clé configurée, l'APK release est signé avec la clé de debug
            // (utilisable en démo, jamais distribué en production).
            signingConfig = signingConfigs.findByName("release") ?: signingConfigs.getByName("debug")
        }
    }
}

// Firebase (push) seulement si le flavor fournit son google-services.json.
if (fileTree("src").matching { include("*/google-services.json") }.files.isNotEmpty() ||
    file("google-services.json").exists()
) {
    apply(plugin = "com.google.gms.google-services")
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}
