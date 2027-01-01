plugins { id("com.android.application") }
android {
    namespace = "com.arcshelf.extension.readingtools"
    compileSdk = 36
    defaultConfig { applicationId = namespace; minSdk = 24; targetSdk = 36; versionCode = 4; versionName = "1.0.3" }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17
        isCoreLibraryDesugaringEnabled = true
    }
    testOptions { unitTests.isIncludeAndroidResources = true }
}
dependencies {
    implementation(project(":sdk"))
    coreLibraryDesugaring("com.android.tools:desugar_jdk_libs:2.1.5")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.18.1")
}
