public class Demo
{
    void chain()
    {
        long followUpDelay = scheduling.getJsonNumber(AbstractSchedulingService.FOLLOW_UP_DELAY_KEY_THAT_IS_MUCH_LONGER_THAN_BEFORE)
                                       .longValue();
        long followUpDelay = scheduling.getJsonNumber(AbstractSchedulingService.FOLLOW_UP_DELAY_KEY_THAT_IS_MUCH_LONGER_THAN_BEFORE,
                                                      someOtherParameter)
                                       .longValue();
        long followUpDelay = scheduling.getJsonNumber(someOtherParameter,
                                                      AbstractSchedulingService.FOLLOW_UP_DELAY_KEY_THAT_IS_MUCH_LONGER_THAN_BEFORE)
                                       .longValue();
    }

    void plainCall()
    {
        assertEquals(keySingle, keyDouble,
                     "Single-source and two-source constructors should produce equal keys");
        if (failed) {
            throw new IllegalStateException("Replicator failed to become idle after 20 seconds, aborting....");
        }
    }

    void nestedInAnotherCall()
    {
        list.forEach(foo(AbstractSchedulingService.FOLLOW_UP_DELAY_KEY_THAT_IS_MUCH_LONGER_THAN_ANYTHING_X));
        list.forEach(x -> foo(AbstractSchedulingService.FOLLOW_UP_DELAY_KEY_THAT_IS_MUCH_LONGER_THAN_ANYTHING_X));
        assertThat(e.getMessage(),
                   is(equalTo("Following parameters missing from config file: the.graph.connector.uri")));
        assertEquals(keySingle,
                     foo("Single-source and two-source constructors should produce equal keys ok"));
    }

    void typeArgumentsAreNotArguments()
    {
        counts = new HashMap<String, Integer>(AbstractSchedulingService.FOLLOW_UP_DELAY_KEY_THAT_IS_MUCH_LONGER_THAN_ANYTHING_X);
        for (Entry<String, Integer> entry : lookup(AbstractSchedulingService.FOLLOW_UP_DELAY_KEY_THAT_IS_MUCH_LONGER_THAN_ANYTHING_X)) {
            run(entry);
        }
    }

    void fitsOnItsOwnRow()
    {
        doSomethingWithAValue(
            AbstractSchedulingService.FOLLOW_UP_DELAY_KEY_A_BIT_LONGER);
    }
}
