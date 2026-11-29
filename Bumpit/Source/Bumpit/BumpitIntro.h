#pragma once

#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "GameFramework/PlayerController.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Containers/Ticker.h"
#include "BumpitIntro.generated.h"

class ACameraActor;
class AStaticMeshActor;
class UAudioComponent;

class SBorder;

UCLASS()
class UBumpitDoorTransition : public UGameInstanceSubsystem
{
    GENERATED_BODY()
public:
    void Begin(USoundBase* Creak);
    virtual void Deinitialize() override;
    bool IsActive() const { return Blackout.IsValid(); }
private:
    bool TickFade(float Delta);
    void RemoveOverlay();
    enum class EPhase { Out, Hold, Load, In };
    EPhase Phase = EPhase::Out;
    float Elapsed = 0;
    UPROPERTY() TObjectPtr<UAudioComponent> DoorAudio;
    TSharedPtr<SBorder> Blackout;
    FTSTicker::FDelegateHandle TickHandle;
};

UCLASS()
class ABumpitIntroMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    ABumpitIntroMode();
};

UCLASS()
class ABumpitIntroController : public APlayerController
{
    GENERATED_BODY()
public:
    virtual bool InputKey(const FInputKeyEventArgs& Event) override;
};

UCLASS()
class ABumpitIntro : public AHUD
{
    GENERATED_BODY()
public:
    ABumpitIntro();
    virtual void BeginPlay() override;
    virtual void Tick(float Delta) override;
    virtual void DrawHUD() override;
    void Press(FKey Key);
private:
    friend class FBumpitIntroRoute;
    enum class EPage { Intro, Title, Playing };
    EPage Page = EPage::Intro;
    float Time = 0;
    float PageTime = 0;
    struct FDrop { float Start, Duration, X, Drift, Radius; bool bAudible; };
    TArray<FDrop> Drops;
    UPROPERTY() TArray<TObjectPtr<AStaticMeshActor>> Balls;
    UPROPERTY() TObjectPtr<AStaticMeshActor> Hero;
    UPROPERTY() TObjectPtr<ACameraActor> Camera;
    UPROPERTY() TObjectPtr<UAudioComponent> Music;
    UPROPERTY() TObjectPtr<UStaticMesh> Sphere;
    UPROPERTY() TObjectPtr<UMaterialInterface> Silver;
    UPROPERTY() TObjectPtr<UTexture2D> Logo;
    UPROPERTY() TObjectPtr<USoundBase> DoorCreak;
    UPROPERTY() TObjectPtr<USoundBase> Ping;
    UPROPERTY() TObjectPtr<USoundBase> Thump;
    UPROPERTY() TObjectPtr<USoundBase> Beat;
    UPROPERTY() TObjectPtr<USoundBase> Theme;
    AStaticMeshActor* Piece(UStaticMesh* Mesh, UMaterialInterface* Material, FVector Size, FVector Location);
    void Pose();
    void Title();
    void PlayTheme();
    void PlayHit(USoundBase* Sound, float Volume, float Pitch);
    TArray<TWeakObjectPtr<UAudioComponent>> ActiveHits;
    void StartPlay();
    bool OverButton() const;
    FBox2D ButtonBounds = FBox2D(ForceInit);
};

