import java.util.Properties

plugins { id("com.android.application") }

val secrets = Properties().apply {
    rootProject.file("secrets.properties").takeIf { it.exists() }?.inputStream()?.use { load(it) }
}

android {
    namespace = "dev.nudge.app"
    compileSdk = 36
    defaultConfig {
        applicationId = "dev.nudge.app"
        minSdk = 26
        targetSdk = 36
        versionCode = 1
        versionName = "0.1"
        manifestPlaceholders["MAPS_API_KEY"] = secrets.getProperty("MAPS_API_KEY", "")
    }
    sourceSets.getByName("main").assets.srcDir("../../routes")  // the checked roads, shared with the iPhone app
    compileOptions {
        isCoreLibraryDesugaringEnabled = true
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation("com.google.android.libraries.navigation:navigation:8.2.0")
    coreLibraryDesugaring("com.android.tools:desugar_jdk_libs_nio:2.1.5")
}
