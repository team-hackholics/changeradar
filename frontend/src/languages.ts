// The words of the student pages in Hindi and Marathi. The office works in English.
// The backend translates its own texts (backend/languages.py). A line from the notice is never translated.

export type Language = 'en' | 'hi' | 'mr'

export const languages: { id: Language; name: string }[] = [
  { id: 'en', name: 'English' },
  { id: 'hi', name: 'हिंदी' },
  { id: 'mr', name: 'मराठी' },
]

// For dates and times. "latn" keeps the numbers as 0 to 9, like in the notice.
export const locales: Record<Language, string> = { en: 'en-IN', hi: 'hi-IN-u-nu-latn', mr: 'mr-IN-u-nu-latn' }

// English, then Hindi, then Marathi. The words in {} are filled in by translate().
const words = {
  // Menu and login
  Home: ['होम', 'होम'],
  Ask: ['पूछें', 'विचारा'],
  'My tasks': ['मेरे काम', 'माझी कामे'],
  'My notices': ['मेरे नोटिस', 'माझ्या नोटिसा'],
  'Log out': ['लॉग आउट', 'लॉग आउट'],
  'Main menu': ['मुख्य मेनू', 'मुख्य मेनू'],
  Language: ['भाषा', 'भाषा'],
  'Loading…': ['लोड हो रहा है…', 'लोड होत आहे…'],
  'Loading… This can take a minute if the server was asleep.': [
    'लोड हो रहा है… इसमें एक मिनट लग सकता है।',
    'लोड होत आहे… याला एक मिनिट लागू शकतो.',
  ],
  'We could not reach the backend.': ['सर्वर से संपर्क नहीं हो सका।', 'सर्व्हरशी संपर्क होऊ शकला नाही.'],
  'Something went wrong.': ['कुछ गड़बड़ हो गई।', 'काहीतरी चूक झाली.'],

  // Home
  'Hello, {name}': ['नमस्ते, {name}', 'नमस्कार, {name}'],
  'You have {count} thing to do': ['आपको {count} काम करना है', 'तुम्हाला {count} काम करायचे आहे'],
  'You have {count} things to do': ['आपको {count} काम करने हैं', 'तुम्हाला {count} कामे करायची आहेत'],
  'You have finished everything': ['आपने सब कुछ पूरा कर लिया है', 'तुम्ही सर्व काही पूर्ण केले आहे'],
  'You have nothing to do right now': ['अभी आपको कुछ नहीं करना है', 'आत्ता तुम्हाला काहीही करायचे नाही'],
  'It is {left}.': ['समय: {left}।', 'वेळ: {left}.'],
  'The first one is {left}.': ['पहला काम: {left}।', 'पहिले काम: {left}.'],
  'When a notice changes something for you, it appears here with the line it came from.': [
    'जब कोई नोटिस आपके लिए कुछ बदलता है, तो वह नोटिस की लाइन के साथ यहाँ दिखता है।',
    'एखादी नोटीस तुमच्यासाठी काही बदलते, तेव्हा ते नोटीसमधील ओळीसह इथे दिसते.',
  ],
  'Open my tasks': ['मेरे काम खोलें', 'माझी कामे उघडा'],
  'See my tasks': ['मेरे काम देखें', 'माझी कामे पहा'],
  'Ask a question': ['सवाल पूछें', 'प्रश्न विचारा'],
  Before: ['पहले', 'आधी'],
  Now: ['अब', 'आता'],
  Detail: ['जानकारी', 'माहिती'],
  'It did not mention this.': ['इसमें यह नहीं था।', 'यात हे नव्हते.'],
  'What you do': ['आपको क्या करना है', 'तुम्ही काय करायचे'],
  '{task} by {date}': ['{task} (अंतिम समय: {date})', '{task} (शेवटची वेळ: {date})'],
  'Demo date:': ['डेमो की तारीख:', 'डेमोची तारीख:'],
  'This is not today’s real date.': ['यह आज की असली तारीख नहीं है।', 'ही आजची खरी तारीख नाही.'],
  'What changed': ['क्या बदला', 'काय बदलले'],
  'No revised notice has been approved yet. Do you have one that your office has not put here?': [
    'अभी कोई बदला हुआ नोटिस मंज़ूर नहीं हुआ है। क्या आपके पास ऐसा नोटिस है जो ऑफिस ने यहाँ नहीं डाला?',
    'अजून कोणतीही बदललेली नोटीस मंजूर झालेली नाही. ऑफिसने इथे न टाकलेली नोटीस तुमच्याकडे आहे का?',
  ],
  'Upload it yourself': ['उसे ख़ुद अपलोड करें', 'ती स्वतः अपलोड करा'],
  'You uploaded this notice yourself.': ['यह नोटिस आपने ख़ुद अपलोड किया है।', 'ही नोटीस तुम्ही स्वतः अपलोड केली आहे.'],
  'Your details': ['आपकी जानकारी', 'तुमची माहिती'],
  Branch: ['ब्रांच', 'शाखा'],
  CGPA: ['CGPA', 'CGPA'],
  Subjects: ['विषय', 'विषय'],
  'Placement drive': ['प्लेसमेंट ड्राइव', 'प्लेसमेंट ड्राइव्ह'],
  Scholarship: ['स्कॉलरशिप', 'स्कॉलरशिप'],
  'Applied. Submitted: {list}': ['आवेदन किया है। जमा किया: {list}', 'अर्ज केला आहे. जमा केले: {list}'],
  'Not applied': ['आवेदन नहीं किया', 'अर्ज केलेला नाही'],
  'nothing yet': ['अभी कुछ नहीं', 'अजून काहीही नाही'],
  'Fixed rules compare these details with each notice. We never send them to the AI.': [
    'तय नियम इस जानकारी को हर नोटिस से मिलाते हैं। हम इसे कभी AI को नहीं भेजते।',
    'ठरलेले नियम ही माहिती प्रत्येक नोटीसशी तपासतात. आम्ही ती कधीही AI ला पाठवत नाही.',
  ],

  // What a notice means
  'Changed for you': ['आपके लिए बदला', 'तुमच्यासाठी बदलले'],
  'You can now apply': ['अब आप आवेदन कर सकते हैं', 'आता तुम्ही अर्ज करू शकता'],
  'You can no longer apply': ['अब आप आवेदन नहीं कर सकते', 'आता तुम्ही अर्ज करू शकत नाही'],
  'Nothing changes for you': ['आपके लिए कुछ नहीं बदला', 'तुमच्यासाठी काहीही बदललेले नाही'],
  'The office is checking': ['ऑफिस जाँच रहा है', 'ऑफिस तपासत आहे'],

  // The details of a notice
  Deadline: ['अंतिम तारीख', 'शेवटची तारीख'],
  'Form deadline': ['फ़ॉर्म की अंतिम तारीख', 'अर्जाची शेवटची तारीख'],
  Documents: ['दस्तावेज़', 'कागदपत्रे'],
  Branches: ['ब्रांच', 'शाखा'],
  'Minimum CGPA': ['न्यूनतम CGPA', 'किमान CGPA'],
  'Reporting time': ['पहुँचने का समय', 'पोहोचण्याची वेळ'],
  'Family income limit': ['परिवार की आय की सीमा', 'कौटुंबिक उत्पन्नाची मर्यादा'],
  Subject: ['विषय', 'विषय'],
  'Exam time': ['परीक्षा का समय', 'परीक्षेची वेळ'],
  Hall: ['हॉल', 'हॉल'],
  'Exam fee': ['परीक्षा शुल्क', 'परीक्षा शुल्क'],
  'Rule: active backlogs': ['नियम: बाकी बैकलॉग', 'नियम: बाकी बॅकलॉग'],
  'Rule: year of study': ['नियम: पढ़ाई का साल', 'नियम: शिक्षणाचे वर्ष'],
  'Rule: class 10 marks': ['नियम: कक्षा 10 के अंक', 'नियम: इयत्ता 10 चे गुण'],
  'Rule: class 12 marks': ['नियम: कक्षा 12 के अंक', 'नियम: इयत्ता 12 चे गुण'],
  'Other rule': ['दूसरा नियम', 'इतर नियम'],
  'No such rule': ['ऐसा कोई नियम नहीं', 'असा नियम नाही'],
  None: ['कोई नहीं', 'एकही नाही'],
  'Not clear': ['साफ़ नहीं', 'स्पष्ट नाही'],
  '{money} a year': ['सालाना {money}', 'वार्षिक {money}'],

  // My tasks
  'Due:': ['अंतिम समय:', 'शेवटची वेळ:'],
  Done: ['पूरा हुआ', 'पूर्ण झाले'],
  'To do': ['करना है', 'करायचे आहे'],
  'Good to know': ['जानने के लिए', 'माहितीसाठी'],
  '{count} to do': ['{count} बाकी', '{count} बाकी'],
  '{count} done': ['{count} पूरे', '{count} पूर्ण'],
  'Automatic reminder:': ['अपने आप भेजा गया रिमाइंडर:', 'आपोआप पाठवलेले रिमाइंडर:'],
  'Reminder from the office:': ['ऑफिस का रिमाइंडर:', 'ऑफिसकडून रिमाइंडर:'],
  'you have not finished this yet.': ['आपने यह अभी पूरा नहीं किया है।', 'तुम्ही हे अजून पूर्ण केलेले नाही.'],
  'Sent {date}': ['भेजा गया: {date}', 'पाठवले: {date}'],
  'From the notice, page {page}': ['नोटिस से, पेज {page}', 'नोटीसमधून, पान {page}'],
  'The office confirms this after you have paid.': [
    'आपके शुल्क भरने के बाद कॉलेज ऑफिस इसकी पुष्टि करता है।',
    'तुम्ही शुल्क भरल्यानंतर कॉलेज ऑफिस याची खात्री करते.',
  ],
  'Mark as done': ['पूरा हुआ, ऐसा चुनें', 'पूर्ण झाले म्हणून नोंदवा'],
  'Add to calendar': ['कैलेंडर में जोड़ें', 'कॅलेंडरमध्ये जोडा'],
  'Nothing for {name} right now. A task appears here after the office approves a change that affects them.': [
    '{name}, अभी यहाँ कुछ नहीं है। जब ऑफिस आपसे जुड़ा कोई बदलाव मंज़ूर करेगा, तो काम यहाँ दिखेगा।',
    '{name}, आत्ता इथे काहीही नाही. ऑफिसने तुमच्याशी संबंधित बदल मंजूर केल्यावर काम इथे दिसेल.',
  ],

  // Calendar
  'Deadline: {task}': ['अंतिम समय: {task}', 'शेवटची वेळ: {task}'],
  'From the notice: "{line}"': ['नोटिस से: "{line}"', 'नोटीसमधून: "{line}"'],
  'Notices can change again, so check ChangeRadar before this date.': [
    'नोटिस फिर बदल सकता है, इसलिए इस तारीख से पहले ChangeRadar देखें।',
    'नोटीस पुन्हा बदलू शकते, म्हणून या तारखेआधी ChangeRadar पहा.',
  ],

  // Report a mistake
  'My details are wrong': ['मेरी जानकारी ग़लत है', 'माझी माहिती चुकीची आहे'],
  'The notice was read wrong': ['नोटिस ग़लत पढ़ा गया', 'नोटीस चुकीची वाचली गेली'],
  'Something else': ['कुछ और', 'दुसरे काही'],
  Fits: ['ठीक है', 'जुळते'],
  'Does not fit': ['मेल नहीं खाता', 'जुळत नाही'],
  'Notice:': ['नोटिस:', 'नोटीस:'],
  '(confirmed by the office, because the line was unclear)': [
    '(लाइन साफ़ नहीं थी, इसलिए ऑफिस ने पुष्टि की)',
    '(ओळ स्पष्ट नव्हती, म्हणून ऑफिसने खात्री केली)',
  ],
  'Checked again: the result is the same.': ['फिर से जाँचा: नतीजा वही है।', 'पुन्हा तपासले: निकाल तोच आहे.'],
  'Checked again: the result is different now.': ['फिर से जाँचा: नतीजा अब अलग है।', 'पुन्हा तपासले: निकाल आता वेगळा आहे.'],
  Answered: ['जवाब मिला', 'उत्तर मिळाले'],
  'Sent to the office': ['ऑफिस को भेजा गया', 'ऑफिसला पाठवले'],
  'You reported:': ['आपने बताया:', 'तुम्ही कळवले:'],
  'The office says that the result is right.': ['ऑफिस का कहना है कि नतीजा सही है।', 'ऑफिसचे म्हणणे आहे की निकाल बरोबर आहे.'],
  'The office says that you are right.': ['ऑफिस का कहना है कि आप सही हैं।', 'ऑफिसचे म्हणणे आहे की तुमचे बरोबर आहे.'],
  'See the proof': ['सबूत देखें', 'पुरावा पहा'],
  'Your results': ['आपके नतीजे', 'तुमचे निकाल'],
  'Does something look wrong? Tell the office. We first work out your result again, and send it with the proof.': [
    'कुछ ग़लत लग रहा है? ऑफिस को बताएँ। हम पहले आपका नतीजा फिर से निकालते हैं, और सबूत के साथ भेजते हैं।',
    'काही चुकीचे वाटते का? ऑफिसला सांगा. आम्ही आधी तुमचा निकाल पुन्हा काढतो, आणि पुराव्यासह पाठवतो.',
  ],
  'What is wrong?': ['क्या ग़लत है?', 'काय चुकीचे आहे?'],
  'Tell the office more': ['ऑफिस को और बताएँ', 'ऑफिसला अधिक सांगा'],
  'For example: my CGPA is 7.6 since the last result': [
    'जैसे: पिछले रिज़ल्ट के बाद मेरा CGPA 7.6 है',
    'उदाहरणार्थ: मागील निकालानंतर माझा CGPA 7.6 आहे',
  ],
  'Checking…': ['जाँच रहे हैं…', 'तपासत आहे…'],
  'Check again and send': ['फिर से जाँचें और भेजें', 'पुन्हा तपासा आणि पाठवा'],
  Cancel: ['रद्द करें', 'रद्द करा'],
  'Report a mistake': ['ग़लती बताएँ', 'चूक कळवा'],

  // Ask
  'Ask ChangeRadar': ['ChangeRadar से पूछें', 'ChangeRadar ला विचारा'],
  'Ask about your notices in your own words. Every answer shows the line it comes from.': [
    'अपने नोटिस के बारे में अपने शब्दों में पूछें। हर जवाब के साथ नोटिस की लाइन दिखती है।',
    'तुमच्या नोटिसांबद्दल तुमच्या शब्दांत विचारा. प्रत्येक उत्तरासोबत नोटीसमधील ओळ दिसते.',
  ],
  'Can I still apply?': ['क्या अब भी आवेदन हो सकता है?', 'अजूनही अर्ज करता येईल का?'],
  'What do I have to do?': ['मुझे क्या करना है?', 'मला काय करायचे आहे?'],
  'Which documents do I need?': ['मुझे कौन से दस्तावेज़ चाहिए?', 'मला कोणती कागदपत्रे लागतील?'],
  'What changed?': ['क्या बदला है?', 'काय बदलले आहे?'],
  'Your question': ['आपका सवाल', 'तुमचा प्रश्न'],
  'For example: can I still apply?': ['जैसे: क्या अब भी आवेदन हो सकता है?', 'उदाहरणार्थ: अजूनही अर्ज करता येईल का?'],
  'Looking…': ['ढूँढ रहे हैं…', 'शोधत आहे…'],
  'Your question goes to an AI service, so leave out private details. We never add your name, marks or income.': [
    'आपका सवाल एक AI सेवा को जाता है, इसलिए निजी जानकारी न लिखें। हम आपका नाम, अंक या आय कभी नहीं जोड़ते।',
    'तुमचा प्रश्न एका AI सेवेला जातो, म्हणून खाजगी माहिती लिहू नका. आम्ही तुमचे नाव, गुण किंवा उत्पन्न कधीही जोडत नाही.',
  ],
  'Choosing what to look up…': ['तय कर रहे हैं कि क्या देखना है…', 'काय पाहायचे ते ठरवत आहे…'],
  'One detail': ['एक जानकारी', 'एक माहिती'],
  'What it means for you': ['आपके लिए इसका मतलब', 'तुमच्यासाठी याचा अर्थ'],
  'Everything that changed': ['जो कुछ बदला', 'जे काही बदलले'],
  'Your open tasks': ['आपके बाकी काम', 'तुमची बाकी कामे'],
  'The task you may have finished': ['वह काम जो शायद आपने पूरा किया', 'तुम्ही कदाचित पूर्ण केलेले काम'],
  '{what}, in {notice}': ['{what}, नोटिस: {notice}', '{what}, नोटीस: {notice}'],
  'You have nothing left to do.': ['आपका कोई काम बाकी नहीं है।', 'तुमचे कोणतेही काम बाकी नाही.'],
  'You have nothing left to do for {notice}.': ['{notice} के लिए आपका कोई काम बाकी नहीं है।', '{notice} साठी तुमचे कोणतेही काम बाकी नाही.'],
  'Due {date}': ['अंतिम समय: {date}', 'शेवटची वेळ: {date}'],
  'Marked as done.': ['पूरा हुआ, दर्ज कर लिया।', 'पूर्ण झाले, नोंद केली.'],
  'Is this what you finished?': ['क्या आपने यही पूरा किया है?', 'तुम्ही हेच पूर्ण केले आहे का?'],
  'Yes, mark as done': ['हाँ, पूरा हुआ', 'हो, पूर्ण झाले'],
  'Before: {value}': ['पहले: {value}', 'आधी: {value}'],
  'This did not change.': ['यह नहीं बदला।', 'हे बदललेले नाही.'],
  'The line was unclear, so it was confirmed by a person.': [
    'लाइन साफ़ नहीं थी, इसलिए एक व्यक्ति ने इसकी पुष्टि की।',
    'ओळ स्पष्ट नव्हती, म्हणून एका व्यक्तीने याची खात्री केली.',
  ],
  'No revised notice has been approved for you yet, so there is nothing to look up.': [
    'आपके लिए अभी कोई बदला हुआ नोटिस मंज़ूर नहीं हुआ है, इसलिए देखने के लिए कुछ नहीं है।',
    'तुमच्यासाठी अजून कोणतीही बदललेली नोटीस मंजूर झालेली नाही, म्हणून पाहण्यासारखे काही नाही.',
  ],
  'I could not find that in your notices. I can look up dates, documents, who can apply, halls and your tasks.': [
    'यह आपके नोटिस में नहीं मिला। मैं तारीखें, दस्तावेज़, कौन आवेदन कर सकता है, हॉल और आपके काम देख सकता हूँ।',
    'हे तुमच्या नोटिसांमध्ये सापडले नाही. मी तारखा, कागदपत्रे, कोण अर्ज करू शकतो, हॉल आणि तुमची कामे पाहू शकतो.',
  ],
  'How I found this': ['यह कैसे मिला', 'हे कसे सापडले'],
  'The AI read your question and chose what to look up. It did not see your details.': [
    'AI ने आपका सवाल पढ़ा और तय किया कि क्या देखना है। उसने आपकी जानकारी नहीं देखी।',
    'AI ने तुमचा प्रश्न वाचला आणि काय पाहायचे ते ठरवले. त्याने तुमची माहिती पाहिली नाही.',
  ],
  'The AI could not help this time, so I matched the words in your question.': [
    'इस बार AI मदद नहीं कर पाया, इसलिए मैंने आपके सवाल के शब्दों से खोजा।',
    'या वेळी AI मदत करू शकला नाही, म्हणून मी तुमच्या प्रश्नातील शब्दांवरून शोधले.',
  ],
  'Looked up: {what}': ['देखा: {what}', 'पाहिले: {what}'],
  'Every line above comes from an approved notice, not from the AI.': [
    'ऊपर की हर लाइन मंज़ूर नोटिस से है, AI से नहीं।',
    'वरील प्रत्येक ओळ मंजूर नोटीसमधून आहे, AI कडून नाही.',
  ],

  // My notices
  'Got a revised notice that your office has not put here yet? Upload both versions and see what changes for you.': [
    'क्या आपके पास बदला हुआ नोटिस है जो ऑफिस ने अभी यहाँ नहीं डाला? दोनों नोटिस अपलोड करें और देखें कि आपके लिए क्या बदला।',
    'ऑफिसने अजून इथे न टाकलेली बदललेली नोटीस तुमच्याकडे आहे का? दोन्ही नोटिसा अपलोड करा आणि तुमच्यासाठी काय बदलले ते पहा.',
  ],
  'Other students cannot see what you upload here.': [
    'आप यहाँ जो अपलोड करते हैं, वह दूसरे छात्र नहीं देख सकते।',
    'तुम्ही इथे अपलोड केलेले इतर विद्यार्थी पाहू शकत नाहीत.',
  ],
  'Old notice (PDF)': ['पुराना नोटिस (PDF)', 'जुनी नोटीस (PDF)'],
  'Revised notice (PDF)': ['बदला हुआ नोटिस (PDF)', 'बदललेली नोटीस (PDF)'],
  'Reading…': ['पढ़ रहे हैं…', 'वाचत आहे…'],
  'Check my notice': ['मेरा नोटिस जाँचें', 'माझी नोटीस तपासा'],
  'Reading the notices. This can take a minute if the server was asleep. A scan takes about a minute for each page.': [
    'नोटिस पढ़ रहे हैं। इसमें एक मिनट लग सकता है। स्कैन के हर पेज में लगभग एक मिनट लगता है।',
    'नोटिसा वाचत आहे. याला एक मिनिट लागू शकतो. स्कॅनच्या प्रत्येक पानाला सुमारे एक मिनिट लागतो.',
  ],
  'Please check': ['जाँच लें', 'तपासा'],
  'Needs your answer': ['आपका जवाब चाहिए', 'तुमचे उत्तर हवे'],
  Confirmed: ['पुष्टि हो गई', 'खात्री केली'],
  '{old} compared with {new}': ['{old} की तुलना {new} से', '{old} ची तुलना {new} शी'],
  'The revised notice has an earlier date than the old one. Please check that you did not swap the two files.': [
    'बदले हुए नोटिस की तारीख पुराने नोटिस से पहले की है। जाँच लें कि दोनों फ़ाइलें आपस में बदल तो नहीं गईं।',
    'बदललेल्या नोटीसची तारीख जुन्या नोटीसच्या आधीची आहे. दोन्ही फाईल्सची अदलाबदल झाली नाही ना, ते तपासा.',
  ],
  'The AI was not available, so we used a saved reading of this sample notice.': [
    'AI उपलब्ध नहीं था, इसलिए हमने इस नमूना नोटिस की पहले से सेव की गई जानकारी इस्तेमाल की।',
    'AI उपलब्ध नव्हते, म्हणून आम्ही या नमुना नोटीसची आधी जतन केलेली माहिती वापरली.',
  ],
  'Read from a scan. Please check these lines against the PDF before you confirm.': [
    'यह स्कैन से पढ़ा गया है। पुष्टि करने से पहले इन लाइनों को PDF से मिलाएँ।',
    'हे स्कॅनमधून वाचले आहे. खात्री करण्याआधी या ओळी PDF शी तपासा.',
  ],
  'The office has now decided about this notice, so its answer counts instead of yours.': [
    'ऑफिस ने अब इस नोटिस पर फ़ैसला कर दिया है, इसलिए आपके जवाब की जगह ऑफिस का जवाब मान्य है।',
    'ऑफिसने आता या नोटीसबद्दल निर्णय घेतला आहे, म्हणून तुमच्या उत्तराऐवजी ऑफिसचे उत्तर ग्राह्य आहे.',
  ],
  'See your tasks': ['अपने काम देखें', 'तुमची कामे पहा'],
  'Nothing important changed between these two notices.': [
    'इन दोनों नोटिस के बीच कुछ ज़रूरी नहीं बदला।',
    'या दोन नोटिसांमध्ये महत्त्वाचे काहीही बदललेले नाही.',
  ],
  'What this means for you': ['आपके लिए इसका मतलब', 'तुमच्यासाठी याचा अर्थ'],
  'We can show what changed, but tasks for this kind of notice are not ready yet.': [
    'हम दिखा सकते हैं कि क्या बदला, लेकिन इस तरह के नोटिस के काम अभी तैयार नहीं हैं।',
    'काय बदलले ते आम्ही दाखवू शकतो, पण अशा नोटीसची कामे अजून तयार नाहीत.',
  ],
  'Your result depends on your answers below.': [
    'आपका नतीजा नीचे दिए आपके जवाबों पर निर्भर है।',
    'तुमचा निकाल खालील तुमच्या उत्तरांवर अवलंबून आहे.',
  ],
  'You confirmed everything.': ['आपने सब कुछ पक्का कर दिया है।', 'तुम्ही सर्व गोष्टींची खात्री केली आहे.'],
  '{count} of {all} changes confirmed.': ['{all} में से {count} बदलाव की पुष्टि हुई।', '{all} पैकी {count} बदलांची खात्री झाली.'],
  'Your tasks appear after you confirm the changes they depend on.': [
    'जब आप ज़रूरी बदलावों की पुष्टि कर देंगे, तब आपके काम दिखेंगे।',
    'तुम्ही आवश्यक बदलांची खात्री केल्यावर तुमची कामे दिसतील.',
  ],
  'Confirm these {count} changes': ['इन {count} बदलावों की पुष्टि करें', 'या {count} बदलांची खात्री करा'],
  'Compare them with your PDF first. You cannot undo this. If a line is wrong, do not confirm it.': [
    'पहले इन्हें अपने PDF से मिलाएँ। इसे वापस नहीं ले सकते। अगर कोई लाइन ग़लत है, तो पुष्टि न करें।',
    'आधी हे तुमच्या PDF शी तपासा. हे मागे घेता येणार नाही. एखादी ओळ चुकीची असल्यास खात्री करू नका.',
  ],
  '(your answer)': ['(आपका जवाब)', '(तुमचे उत्तर)'],
  'New notice, page {page}': ['नया नोटिस, पेज {page}', 'नवीन नोटीस, पान {page}'],
  'The new notice does not mention this.': ['नए नोटिस में यह नहीं है।', 'नवीन नोटीसमध्ये हे नाही.'],
  'Not sure? Ask your college office first. Please do not guess.': [
    'पक्का नहीं पता? पहले अपने कॉलेज ऑफिस से पूछें। अंदाज़ा न लगाएँ।',
    'खात्री नाही? आधी तुमच्या कॉलेज ऑफिसला विचारा. अंदाज लावू नका.',
  ],
  Confirm: ['पुष्टि करें', 'खात्री करा'],
  Yes: ['हाँ', 'हो'],
  No: ['नहीं', 'नाही'],
  'Your answer: {value}': ['आपका जवाब: {value}', 'तुमचे उत्तर: {value}'],
  'Change answer': ['जवाब बदलें', 'उत्तर बदला'],
  'For example 250000': ['जैसे 250000', 'उदाहरणार्थ 250000'],
  'For example 1200': ['जैसे 1200', 'उदाहरणार्थ 1200'],
  'Use commas between items': ['चीज़ों के बीच कॉमा लगाएँ', 'गोष्टींमध्ये स्वल्पविराम द्या'],
  'Save answer': ['जवाब सेव करें', 'उत्तर जतन करा'],
} satisfies Record<string, [hindi: string, marathi: string]>

// Only these texts can be used, so a text without a translation stops the build.
export type Text = keyof typeof words

export function translate(text: Text, language: Language, fill: Record<string, string | number> = {}): string {
  const shown = language === 'en' ? text : words[text][language === 'hi' ? 0 : 1]
  return shown.replace(/\{(\w+)\}/g, (hole, name: string) => String(fill[name] ?? hole))
}
