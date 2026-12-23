"""What the practice voices say."""

WAKE = ["Hey Symphony.", "Hey, Symphony!", "Hey Symphony?", "hey symphony", "Hey Symphony,"]

# Sounds close to the wake phrase, so the model has to learn the difference
LOOKALIKES = """
Hey sympathy.
Hey Stephanie.
Hey simply.
Hey Tiffany.
Hey Timothy.
Hey Sydney.
Hey Cynthia.
Hey some funny.
Hey Siri.
Hey Jarvis.
Hey Google.
Hey Sophie.
Hey seventy.
Hey so many.
Hey Sam.
Hey somebody.
Hey seven.
Hey simple.
Hey system.
Hey infinity.
Symphony.
The symphony.
A symphony.
His symphony.
In symphony.
Play symphony.
My symphony.
Sympathy.
Epiphany.
Symptoms.
Hey, simply put, I disagree.
Hey, sympathy is not enough.
Hey, some funny thing happened.
Hey Stephanie, are you coming?
Hey, it's the phone.
Hey, listen.
Hey, sit down for me.
Hey you.
Hey.
Hey there.
They simply knew.
Say something funny.
He is infinitely better.
Hey, send me the file.
Hey, seen any good movies?
The Atlanta Symphony Orchestra played.
Beethoven's ninth symphony is long.
Hey, sing for me.
Hey, since many of us left.
Hey silly.
Hey cinema.
Hey, similarly.
Hey, symmetry matters.
Hey, assembly is hard.
Hey similarly.
Hey send me the
Hey some of these
Hey Sydney, are you there?
Hey sofa.
Hey safety.
Hey sister.
Hey Sarah.
Hey stuff any.
Hey company.
Hey honey.
Hey Bethany.
Hey Anthony.
Hey seriously.
""".strip().splitlines()

# Ordinary talking
TALKING = """
what time are we leaving tonight
I told him he should call me back
did you finish the homework yet
let's grab some food after class
no way, that is actually crazy
can you turn the music down please
I have been working on this all day
she said the meeting got moved to Friday
yeah I'm on my way right now
hey can you help me with this
hey what's going on man
hey did you see the game last night
bro that was so funny
where did you put my charger
we should go to the gym later
I don't really know how to feel about that
okay but why would you do that
the weather is so nice today
hey mom I'll call you later
I need to submit this by midnight
The bus gets here in about ten minutes.
Put the laundry in the dryer when it stops.
My sister is flying in on Thursday morning.
You need to restart the server after every change.
The library closes early on Sundays.
I think the blue one looks better on you.
Turn left at the light and park behind the building.
We ran out of milk and eggs again.
The professor moved the exam to next week.
He plays guitar in a band with his cousins.
Make sure the front door is locked tonight.
There were a lot of people at the concert.
This recipe takes about forty five minutes.
I left my jacket at the office yesterday.
The package should arrive before noon.
She is studying biology and computer science.
Our team won the last three games in a row.
Can you send me the slides from class?
The movie was longer than I expected.
Please keep your phone on silent in here.
It might rain this afternoon, so bring an umbrella.
They are building a new gym across the street.
I usually wake up around seven thirty.
The coffee shop on the corner has free wifi.
Most of the traffic clears up after six.
That song has been stuck in my head all day.
We should book the flights before prices go up.
My phone battery dies way too fast.
The meeting starts in five minutes, are you ready?
I have never tried sushi before.
Your appointment is at a quarter past three.
The kids are playing outside with the dog.
He said the update fixed the problem.
You can pay online or at the front desk.
I need to buy a birthday gift for my mom.
The train was delayed because of the storm.
Everything on the second shelf is half off.
Let me know when you get home safe.
The new version is faster and uses less memory.
She painted the whole room in one afternoon.
""".strip().splitlines()
