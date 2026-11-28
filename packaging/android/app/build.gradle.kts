import org.gradle.api.tasks.Sync

plugins {
    id("com.android.application")
}

// If the team supplies frontend/public/logo.svg, bundle it automatically. Until
// then the mobile frontend shows the text placeholder (logo is never drawn here).
// Sync also removes a stale logo from build/ when the source file disappears.
val copyLogo = tasks.register<Sync>("copyLogo") {
    from(fileTree(rootProject.file("../../frontend/public")) { include("logo.png") })
    into(layout.buildDirectory.dir("generated/logo/www"))
}

// Server URL baked into the APK (same idea as DESKTOP_API_URL in the Electron build).
// Override with: ./gradlew assembleDebug -PapiBaseUrl="http://192.168.240.1:8000"
val apiBaseUrl: String =
    (project.findProperty("apiBaseUrl") as String?)
        ?: System.getenv("ANDROID_API_BASE_URL")
        ?: "http://192.168.240.1:8000" // Waydroid host bridge; can be changed in the app
val escapedApiBaseUrl = apiBaseUrl.replace("\\", "\\\\").replace("\"", "\\\"")

android {
    namespace = "cz.meziradky.komplikace"
    compileSdk = 35

    defaultConfig {
        applicationId = "cz.meziradky.komplikace"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"

        buildConfigField("String", "API_BASE_URL", "\"$escapedApiBaseUrl\"")
    }

    buildFeatures {
        buildConfig = true
    }

    sourceSets.getByName("main").assets.srcDir(layout.buildDirectory.dir("generated/logo"))

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

tasks.named("preBuild").configure { dependsOn(copyLogo) }
