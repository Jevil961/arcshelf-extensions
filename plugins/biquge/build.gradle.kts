plugins { id("com.android.application") }
android {
    namespace = "com.arcshelf.extension.biquge"
    compileSdk = 36
    defaultConfig { applicationId = namespace; minSdk = 24; targetSdk = 36; versionCode = 5; versionName = "1.0.4" }
    sourceSets["main"].java.srcDir("../shared")
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17
        isCoreLibraryDesugaringEnabled = true
    }
}
dependencies {
    implementation(project(":sdk"))
    implementation("org.jsoup:jsoup:1.24.1")
    coreLibraryDesugaring("com.android.tools:desugar_jdk_libs:2.1.5")
}
