public class Demo
{
    void run()
    {
        if (ready) {
            start();
        }  // the common case
        else if (waiting) {
            wait();
        } /* fall back */ else {
            stop();
        }
    }
}
