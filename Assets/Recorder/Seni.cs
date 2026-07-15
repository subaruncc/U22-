using UnityEngine;
using UnityEngine.SceneManagement; 

public class Seni : MonoBehaviour
{

    public static bool shouldStartRecordingImmediately = false;

    public void StartRecording()
    {

        shouldStartRecordingImmediately = true;

        SceneManager.LoadScene("rokugaScene");
    }
}