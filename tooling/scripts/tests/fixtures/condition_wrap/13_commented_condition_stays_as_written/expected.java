public class Demo
{
    void run()
    {
        while (aaaaaaaaaaaaaaaa && bbbbbbbbbbbbb // explain why this condition is required here ok
               && cccc)
        {
            step();
        }
        while (firstConditionWithALongName && secondConditionWithALongNameToo && thirdOne
               // a comment between the operands
               && fourth)
        {
            step();
        }
        synchronized (lockObjectWithAVeryLongNameThatIsLong // explain the lock choice right here
                      )
        {
            step();
        }
    }
}
