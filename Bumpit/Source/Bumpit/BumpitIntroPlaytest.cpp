#if WITH_DEV_AUTOMATION_TESTS
#include "BumpitIntro.h"
#include "Components/AudioComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/AutomationTest.h"
#include "UnrealClient.h"

class FBumpitIntroRoute : public IAutomationLatentCommand
{
public:
    explicit FBumpitIntroRoute(FAutomationTestBase* InTest) : Test(InTest) {}
    virtual bool Update() override
    {
        if (FPlatformTime::Seconds()>Deadline)
        {
            Test->AddError(FString::Printf(TEXT("Intro route timed out at step %d"),Step));
            return true;
        }
        UWorld* World=GEngine->GameViewport ? GEngine->GameViewport->GetWorld() : nullptr;
        APlayerController* PC=World ? World->GetFirstPlayerController() : nullptr;
        if (!PC || !PC->GetHUD()) return false;
        auto* Intro=Cast<ABumpitIntro>(PC->GetHUD());
        using Page=ABumpitIntro::EPage;
        auto Key=[&](FKey K,EInputEvent E)
        {
            FInputKeyEventArgs Event;
            Event.Key=K;
            Event.Event=E;
            PC->InputKey(Event);
        };
        if (Step==0)
        {
            if (!Test->TestNotNull(TEXT("Default game boots into dedicated intro"),Intro)) return true;
            // Reset the same map so test discovery latency cannot skip the animation.
            UGameplayStatics::OpenLevel(World,FName(*World->GetMapName()));
            Old=Intro;
            ++Step;
        }
        else if (Step==1 && Intro && Intro!=Old.Get() && !bCapturedRain && Intro->Time>=3 && Intro->Time<5)
        {
            Shot(TEXT("Rain"));
            bCapturedRain=true;
        }
        else if (Step==1 && Intro && Intro!=Old.Get() && Intro->Time>=6 && Intro->Time<8)
        {
            Test->TestNotNull(TEXT("Impact logo loaded"),Intro->Logo.Get());
            Shot(TEXT("Impact"));
            ++Step;
        }
        else if (Step==2 && Intro && Intro->Page==Page::Title)
        {
            Shot(TEXT("Title"));
            Old=Intro;
            UGameplayStatics::OpenLevel(World,FName(*World->GetMapName()));
            ++Step;
        }
        else if (Step==3 && Intro && Intro!=Old.Get() && Intro->Time>.35f)
        {
            Key(EKeys::SpaceBar,IE_Pressed);
            Key(EKeys::SpaceBar,IE_Repeat);
            Key(EKeys::SpaceBar,IE_Released);
            Test->TestTrue(TEXT("Skip and held-key repeat stop at title"),Intro->Page==Page::Title);
            ++Step;
        }
        else if (Step==4 && Intro && Intro->ButtonBounds.bIsValid)
        {
            Test->TestNotNull(TEXT("Door creak loaded"),Intro->DoorCreak.Get());
            const FVector2D Center=Intro->ButtonBounds.GetCenter();
            PC->SetMouseLocation(FMath::RoundToInt(Center.X),FMath::RoundToInt(Center.Y));
            Key(EKeys::LeftMouseButton,IE_Pressed);
            Key(EKeys::LeftMouseButton,IE_Released);
            Test->TestFalse(TEXT("Theme stopped on logo click"), IsValid(Intro->Music) && Intro->Music->IsPlaying());
            Test->TestTrue(TEXT("All intro hits stopped on logo click"), Intro->ActiveHits.IsEmpty());
            ++Step;
        }
        else if (Step==5 && World->GetMapName().EndsWith(TEXT("BumpitCell")))
        {
            if (World->GetGameInstance()->GetSubsystem<UBumpitDoorTransition>()->IsActive()) return false;
            Test->TestEqual(TEXT("Existing play HUD visible after fade-in"),PC->GetHUD()->GetClass()->GetName(),FString(TEXT("BP_BumpitHUD_C")));
            return true;
        }
        return false;
    }
private:
    void Shot(const TCHAR* Name)
    {
        if (FParse::Param(FCommandLine::Get(),TEXT("IntroScreenshots")))
            FScreenshotRequest::RequestScreenshot(FString(TEXT("Intro"))+Name,false,false);
    }
    FAutomationTestBase* Test;
    double Deadline=FPlatformTime::Seconds()+80;
    bool bCapturedRain=false;
    int32 Step=0;
    TWeakObjectPtr<ABumpitIntro> Old;
};
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FBumpitIntroTest,"Bumpit.Game.IntroRoute",EAutomationTestFlags::ClientContext | EAutomationTestFlags::EngineFilter)
bool FBumpitIntroTest::RunTest(const FString&)
{
    ADD_LATENT_AUTOMATION_COMMAND(FBumpitIntroRoute(this));
    return true;
}
#endif

