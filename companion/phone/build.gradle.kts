import java.io.File
import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
}

fun loadUploadSigning(): Map<String, String> {
    val result = mutableMapOf<String, String>()
    val envFile = File(System.getenv("KEY_ENV") ?: "${System.getProperty("user.home")}/.android/aviator1-upload.env")
    if (envFile.isFile) {
        envFile.readLines().forEach { raw ->
            val line = raw.trim()
            if (line.isNotEmpty() && !line.startsWith("#") && line.contains("=")) {
                val (k, v) = line.split("=", limit = 2)
                result[k.trim()] = v.trim().trim('"', '\'')
            }
        }
    }
    listOf("UPLOAD_KEYSTORE", "UPLOAD_KEY_ALIAS", "UPLOAD_STORE_PASS", "UPLOAD_KEY_PASS").forEach { key ->
        System.getenv(key)?.takeIf { it.isNotBlank() }?.let { result[key] = it }
    }
    return result
}

val uploadSigning = loadUploadSigning()
val hasUploadKey = uploadSigning["UPLOAD_KEYSTORE"]?.let { File(it).isFile } == true

android {
    namespace = "com.ysoulieres.watchfacerpro"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.ysoulieres.watchfacerpro"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "1.0.0"
    }

    signingConfigs {
        if (hasUploadKey) {
            create("release") {
                storeFile = File(uploadSigning.getValue("UPLOAD_KEYSTORE"))
                storePassword = uploadSigning.getValue("UPLOAD_STORE_PASS")
                keyAlias = uploadSigning.getValue("UPLOAD_KEY_ALIAS")
                keyPassword = uploadSigning.getValue("UPLOAD_KEY_PASS")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = if (hasUploadKey) signingConfigs.getByName("release") else signingConfigs.getByName("debug")
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        compose = true
    }

    androidResources {
        // Store watch face APK payloads uncompressed for fast Data Layer streaming
        noCompress += "apk"
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.activity.compose)

    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.graphics)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons)

    implementation(libs.play.services.wearable)
    implementation(libs.play.billing.ktx)
    implementation(libs.androidx.wear.remote.interactions)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.kotlinx.coroutines.play.services)
    implementation(libs.kotlinx.coroutines.guava)
}
