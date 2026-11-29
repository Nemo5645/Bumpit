#include "BumpitIntro.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/AudioComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/Texture2D.h"
#include "InputKeyEventArgs.h"
#include "Engine/GameViewportClient.h"
#include "Widgets/Layout/SBorder.h"
#include "Styling/CoreStyle.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundWave.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
constexpr float Impact = 6.f;
FVector Stage(float X, float Y, float Height = 80) { return FVector(-Y, X, Height); }
float Smooth(float T) { T = FMath::Clamp(T, 0.f, 1.f); return T*T*(3-2*T); }
template<class T> T* Asset(const TCHAR* Path) { return ConstructorHelpers::FObjectFinder<T>(Path).Object; }
}

void UBumpitDoorTransition::Begin(USoundBase* Creak)
{
    auto* Viewport = GetGameInstance()->GetGameViewportClient();
    if (!Viewport || IsActive()) return;
    DoorAudio = UGameplayStatics::SpawnSound2D(GetWorld(), Creak);
    Phase = EPhase::Out;
    Elapsed = 0;
    Blackout = SNew(SBorder)
        .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
        .BorderBackgroundColor(FLinearColor::Black);
    Blackout->SetRenderOpacity(0);
    Viewport->AddViewportWidgetContent(Blackout.ToSharedRef(), MAX_int32);
    TickHandle = FTSTicker::GetCoreTicker().AddTicker(
        FTickerDelegate::CreateUObject(this,&UBumpitDoorTransition::TickFade));
}

bool UBumpitDoorTransition::TickFade(float Delta)
{
    Elapsed += FMath::Min(Delta,.1f);
    switch (Phase)
    {
    case EPhase::Out:
        Blackout->SetRenderOpacity(Smooth(Elapsed/1.15f));
        if (Elapsed >= 1.15f) { Phase = EPhase::Hold; Elapsed = 0; }
        break;
    case EPhase::Hold:
        if (Elapsed >= .15f && (!IsValid(DoorAudio) || !DoorAudio->IsPlaying()))
        {
            DoorAudio = nullptr;
            Phase = EPhase::Load;
            UGameplayStatics::OpenLevel(GetWorld(),TEXT("/Game/Bumpit/Maps/BumpitCell"));
        }
        break;
    case EPhase::Load:
        if (GetWorld() && GetWorld()->GetMapName().EndsWith(TEXT("BumpitCell")) &&
            GetWorld()->GetFirstPlayerController() && GetWorld()->GetFirstPlayerController()->GetHUD())
        {
            Phase = EPhase::In;
            Elapsed = 0;
        }
        break;
    case EPhase::In:
        Blackout->SetRenderOpacity(1.f-Smooth(Elapsed/1.1f));
        if (Elapsed >= 1.1f)
        {
            RemoveOverlay();
            return false;
        }
        break;
    }
    return true;
}

void UBumpitDoorTransition::RemoveOverlay()
{
    if (auto* Viewport = GetGameInstance()->GetGameViewportClient(); Viewport && Blackout)
        Viewport->RemoveViewportWidgetContent(Blackout.ToSharedRef());
    Blackout.Reset();
}
void UBumpitDoorTransition::Deinitialize()
{
    FTSTicker::GetCoreTicker().RemoveTicker(TickHandle);
    RemoveOverlay();
    Super::Deinitialize();
}

ABumpitIntroMode::ABumpitIntroMode()
{
    HUDClass = ABumpitIntro::StaticClass();
    PlayerControllerClass = ABumpitIntroController::StaticClass();
    DefaultPawnClass = nullptr;
}
bool ABumpitIntroController::InputKey(const FInputKeyEventArgs& Event)
{
    if (Event.Event == IE_Pressed && !Event.Key.IsAnalog())
        if (ABumpitIntro* Intro = Cast<ABumpitIntro>(GetHUD()))
        {
            Intro->Press(Event.Key);
            return true;
        }
    return Super::InputKey(Event);
}
ABumpitIntro::ABumpitIntro()
{
    PrimaryActorTick.bCanEverTick = true;
    Sphere = Asset<UStaticMesh>(TEXT("/Game/Bumpit/Intro/FacetedBall"));
    Silver = Asset<UMaterialInterface>(TEXT("/Game/Bumpit/Materials/MI_Cell_950_960_990"));
    Logo = Asset<UTexture2D>(TEXT("/Game/Bumpit/Intro/Logo"));
    DoorCreak = Asset<USoundBase>(TEXT("/Game/Bumpit/Intro/DoorCreak"));
    Ping = Asset<USoundBase>(TEXT("/Game/Bumpit/Audio/BumperHit1"));
    Thump = Asset<USoundBase>(TEXT("/Game/Bumpit/Audio/Workshop/S_27_Heavy"));
    Beat = Asset<USoundBase>(TEXT("/Game/Bumpit/Intro/RainBeat"));
    Theme = Asset<USoundBase>(TEXT("/Game/Bumpit/Intro/Theme"));
}
AStaticMeshActor* ABumpitIntro::Piece(UStaticMesh* Mesh, UMaterialInterface* Material, FVector Size, FVector Location)
{
    auto* Actor = GetWorld()->SpawnActor<AStaticMeshActor>(Location, FRotator::ZeroRotator);
    auto* Part = Actor->GetStaticMeshComponent();
    Part->SetMobility(EComponentMobility::Movable);
    Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Part->SetStaticMesh(Mesh);
    Part->SetMaterial(0, Material);
    Actor->SetActorScale3D(Size / 100.);
    return Actor;
}
void ABumpitIntro::BeginPlay()
{
    Super::BeginPlay();
    auto* PC = GetOwningPlayerController();
    Camera = GetWorld()->SpawnActor<ACameraActor>(Stage(0,0,1200), FRotator(-90,0,0));
    auto* Lens = Camera->GetCameraComponent();
    Lens->ProjectionMode = ECameraProjectionMode::Orthographic;
    Lens->OrthoWidth = 1280;
    Lens->AspectRatio = 16.f/9;
    Lens->bConstrainAspectRatio = true;
    Lens->PostProcessSettings.bOverride_AutoExposureMethod = true;
    Lens->PostProcessSettings.AutoExposureMethod = AEM_Manual;
    Lens->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
    Lens->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
    PC->bAutoManageActiveCameraTarget = false;
    PC->SetViewTarget(Camera);
    FRandomStream Rng(8137);
    for (int32 I = 0; I < 76; ++I)
    {
        const float StartTime = .12f + 4.35f * FMath::Pow(I / 75.f, .70f);
        const float Radius = I % 14 == 2 ? Rng.FRandRange(46, 62) : Rng.FRandRange(10, 24);
        Drops.Add({StartTime, float(Rng.FRandRange(.54f, .95f)), float(Rng.FRandRange(-655,655)),
            float(Rng.FRandRange(-65,65)), Radius, I % 9 == 0});
    }
    for (const FDrop& Drop : Drops)
        Balls.Add(Piece(Sphere,Silver,FVector(2*Drop.Radius),Stage(0,-700)));
    Hero = Piece(Sphere,Silver,FVector(94),Stage(0,-700));
    Pose();
}
void ABumpitIntro::PlayHit(USoundBase* Sound, float Volume, float Pitch)
{
    ActiveHits.RemoveAll([](const TWeakObjectPtr<UAudioComponent>& Hit) {
        return !Hit.IsValid() || !Hit->IsPlaying();
    });
    if (auto* Hit = UGameplayStatics::SpawnSound2D(this, Sound, Volume, Pitch))
        ActiveHits.Add(Hit);
}

void ABumpitIntro::PlayTheme()
{
    if (Music) Music->Stop();
    Music = UGameplayStatics::SpawnSound2D(this,Theme,.75f);
}
void ABumpitIntro::Title()
{
    if (Time < Impact) PlayTheme();
    Time = 8;
    Page = EPage::Title;
    auto* PC = GetOwningPlayerController();
    PC->bShowMouseCursor = true;
    FInputModeGameAndUI Mode;
    Mode.SetHideCursorDuringCapture(false);
    PC->SetInputMode(Mode);
    PageTime = 0;
    Pose();
    UE_LOG(LogTemp,Display,TEXT("BumpitIntro: Title"));
}
void ABumpitIntro::Tick(float Delta)
{
    Super::Tick(Delta);
    PageTime += FMath::Min(Delta, .25f);
    if (Page == EPage::Intro)
    {
        const float Prev = Time;
        Time += FMath::Min(Delta, .25f);
        // Present the contact pose even when a slow frame straddles the impact.
        if (Prev < Impact && Time >= Impact) Time = Impact;
        auto Crossed = [&](float Mark){ return Prev < Mark && Time >= Mark; };
        for (const FDrop& D : Drops)
            if (D.bAudible && Crossed(D.Start+D.Duration))
                PlayHit(Ping,.48f,1.f+D.Radius*.009f);
        if (Crossed(2.62f)) Music = UGameplayStatics::SpawnSound2D(this,Beat,.8f);
        if (Crossed(Impact))
        {
            PlayHit(Thump,1.f,.76f);
            PlayTheme();
            UE_LOG(LogTemp,Display,TEXT("BumpitIntro: Impact and logo 6.000"));
        }
        if (Time >= 8) Title();
    }
    Pose();
}
void ABumpitIntro::Pose()
{
    const float T = Time;
    for (int32 I=0; I<Drops.Num(); ++I)
    {
        const FDrop& D = Drops[I];
        const float U = (T - D.Start) / D.Duration;
        const bool Visible = U >= 0 && U <= 1;
        Balls[I]->SetActorHiddenInGame(!Visible);
        if (Visible)
            Balls[I]->SetActorLocation(Stage(D.X+D.Drift*U, FMath::Lerp(-440.f,450.f,U*U),100+D.Radius));
    }
    const float A = T - Impact;
    Hero->SetActorHiddenInGame(T < 5.44f || T >= Impact);
    const float Fall = FMath::Clamp((T-5.44f)/.56f,0.f,1.f);
    Hero->SetActorLocation(Stage(0,FMath::Lerp(-425.f,0.f,Fall*Fall),110));
    const float Shake=A>=0 && A<.24f ? 8*FMath::Cos(90*A)*(1-A/.24f) : 0;
    Camera->SetActorLocation(Stage(Shake,0,1200));
}
bool ABumpitIntro::OverButton() const
{
    float X,Y;
    return ButtonBounds.bIsValid && GetOwningPlayerController()->GetMousePosition(X,Y) && ButtonBounds.IsInside(FVector2D(X,Y));
}
void ABumpitIntro::Press(FKey Key)
{
    UE_LOG(LogTemp,Verbose,TEXT("BumpitIntro input %s at %.2f"),*Key.GetFName().ToString(),Time);
    switch (Page)
    {
    case EPage::Intro: Title(); break;
    case EPage::Title:
        if ((Key==EKeys::LeftMouseButton && OverButton()) || Key==EKeys::Enter ||
            Key==EKeys::Gamepad_FaceButton_Bottom) StartPlay();
        break;
    default: break;
    }
}
void ABumpitIntro::StartPlay()
{
    Page=EPage::Playing;
    PageTime=0;
    GetOwningPlayerController()->bShowMouseCursor=false;
    if (IsValid(Music)) Music->Stop();
    for (const auto& Hit : ActiveHits)
        if (Hit.IsValid()) Hit->Stop();
    ActiveHits.Reset();
    GetGameInstance()->GetSubsystem<UBumpitDoorTransition>()->Begin(DoorCreak);
}
void ABumpitIntro::DrawHUD()
{
    Super::DrawHUD();
    if (!Canvas || !Camera || Time<Impact) return;
    const float S=FMath::Min(Canvas->ClipX/1280.f,Canvas->ClipY/720.f);
    const FVector2D Center(Canvas->ClipX*.5,Canvas->ClipY*.5);
    auto Sprite=[&](UTexture2D* Art,float Y,float Width,float Height,float Alpha)
    {
        if (Art) DrawTexture(Art,Center.X-Width*S/2,Center.Y+(Y-Height/2)*S,Width*S,Height*S,
            0,0,1,1,FLinearColor(1,1,1,Alpha));
    };
    const float A=Time-Impact;
    const float Squash=A<.13f ? -.12f*FMath::Sin(PI*A/.13f) :
        A<.32f ? .075f*FMath::Sin(PI*(A-.13f)/.19f) : 0;
    const float Kick = A < .19f ? 9.f*FMath::Cos(86*A)*(1-A/.19f) : 0;
    const float PressScale = Page == EPage::Playing ? 1.f-.055f*(1.f-Smooth(PageTime/.18f)) : 1.f;
    const float Width = 590*(1-Squash*.45f)*PressScale;
    const float Height = 146*(1+Squash)*PressScale;
    const FVector2D HalfSize(Width*S*.5f,Height*S*.5f);
    ButtonBounds=FBox2D(Center-HalfSize,Center+HalfSize);
    Sprite(Logo,Kick,Width,Height,1);
}
