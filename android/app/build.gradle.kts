plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}
// O Python, o Streamlit e o código do Solar são montados a cada build e embutidos no APK.
val pastaDoSolar = layout.buildDirectory.dir("solar-assets")
val montarSolar = tasks.register<Exec>("montarSolar") {
    commandLine(System.getenv("PYTHON") ?: "python3", rootProject.file("web/montar.py").path, pastaDoSolar.get().asFile.path)
}
tasks.named("preBuild") { dependsOn(montarSolar) }

android {
    namespace = "com.solar.roi"
    compileSdk = 36
    defaultConfig {
        applicationId = "com.solar.roi"
        minSdk = 29
        targetSdk = 35
        // O CI passa o número da execução, que sempre cresce: é o que faz o Android aceitar a atualização.
        val code = (System.getenv("APP_VERSION_CODE") ?: "1").toInt()
        versionCode = code
        versionName = "0.1.$code"
    }
    // Chave fixa de uso pessoal (senha no repositório de propósito, como no Plad): com a mesma assinatura, cada APK instala por cima do anterior.
    signingConfigs {
        create("solar") { storeFile = rootProject.file("keystore/solar.jks"); storePassword = "solar-app"; keyAlias = "solar"; keyPassword = "solar-app" }
    }
    buildTypes {
        release {
            signingConfig = signingConfigs.getByName("solar")
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
        }
    }
    sourceSets["main"].assets.srcDir(pastaDoSolar)
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
}
