public class Demo
{
    public static class TestableReplicator
    {
        public TestableReplicator(SzReplicatorOptions options,
                                  boolean             startProcessing)
            throws Exception
        {
        }

        public TestMessageConsumer(int             dequeueCount,
                                   long            dequeueSleep,
                                   long            visibilityTimeout,
                                   List<Message>   messages)
        {
        }

        TestListenerService(
                Map<MessagePart, String>    messagePartMap,
                boolean                     useTestSchedulingService)
        {
        }
    }

    public TestEntityRelationsReportsService(
            ConnectionProvider  connectionProvider,
            Repository          repository)
    {
    }
}
