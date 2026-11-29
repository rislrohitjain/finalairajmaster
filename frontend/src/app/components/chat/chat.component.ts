import { Component, OnInit, OnDestroy, ElementRef, ViewChild, AfterViewChecked } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterModule, Router } from '@angular/router';
import { DomSanitizer, SafeHtml } from '@angular/platform-browser';
import { ChatService, ChatMessage, CapabilityData, ExampleQuestion } from '../../services/chat.service';
import { AuthService } from '../../services/auth.service';
import { UserService, UserProfile } from '../../services/user.service';
import { VoiceAgentComponent } from '../voice-agent/voice-agent.component';

@Component({
  selector: 'app-chat',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule, VoiceAgentComponent],
  templateUrl: './chat.component.html',
  styleUrls: ['./chat.component.css']
})
export class ChatComponent implements OnInit, OnDestroy, AfterViewChecked {
  @ViewChild('scrollContainer') private scrollContainer!: ElementRef;
  @ViewChild('quickChipsContainer') private quickChipsContainer!: ElementRef;

  canScrollQuickLeft: boolean = false;
  canScrollQuickRight: boolean = false;

  sessionId: string = 'session-' + Math.random().toString(36).substring(2, 9);
  messages: ChatMessage[] = [];
  inputQuery: string = '';
  isStreaming: boolean = false;
  isSidebarOpen: boolean = false;
  capabilities: CapabilityData | null = null;
  mcpStatus: any = null;
  supportPhone: string = '89988555525';
  readonly resumeUrl: string = 'https://rohitjain-resume.vercel.app/';
  detectedLocationLabel: string = '';
  detectedPincode: string = '';
  isLocatingUser: boolean = false;
  locationNotice: string = '';
  quickChips: string[] = [
    'Tell me about Muhana village administrative hierarchy',
    'Which division does Balotra district belong to?',
    'Details of pincode 302029',
    'Who heads Sanganer tehsil and panchayat samiti?',
    'List all 10 divisions of Rajasthan',
    'What urban local body covers Malviya Nagar, Jaipur?'
  ];

  // Language Selection ('en' | 'hi' | 'hinglish')
  selectedLanguage: 'en' | 'hi' | 'hinglish' = 'en';

  setLanguage(lang: 'en' | 'hi' | 'hinglish'): void {
    this.selectedLanguage = lang;
  }

  // Chat Font Size Controls (- / + persisted)
  chatFontSize: number = 14;
  readonly minChatFontSize: number = 12;
  readonly maxChatFontSize: number = 22;

  private initFontSize(): void {
    try {
      if (typeof window !== 'undefined') {
        const saved = Number(localStorage.getItem('rajmaster_chat_font_size'));
        if (!Number.isNaN(saved) && saved >= this.minChatFontSize && saved <= this.maxChatFontSize) {
          this.chatFontSize = saved;
        }
      }
    } catch {}
  }

  decreaseFontSize(): void {
    if (this.chatFontSize > this.minChatFontSize) {
      this.chatFontSize -= 1;
      this.saveFontSize();
    }
  }

  increaseFontSize(): void {
    if (this.chatFontSize < this.maxChatFontSize) {
      this.chatFontSize += 1;
      this.saveFontSize();
    }
  }

  resetFontSize(): void {
    this.chatFontSize = 14;
    this.saveFontSize();
  }

  private saveFontSize(): void {
    try {
      if (typeof window !== 'undefined') {
        localStorage.setItem('rajmaster_chat_font_size', String(this.chatFontSize));
      }
    } catch {}
  }

  // Jain Live Voice Agent Full Screen State
  isVoiceAgentOpen: boolean = false;

  openVoiceAgent(): void {
    this.isVoiceAgentOpen = true;
  }

  closeVoiceAgent(): void {
    this.isVoiceAgentOpen = false;
  }

  // Project Guide & Uses Modal State
  isAboutModalOpen: boolean = false;
  aboutLangTab: 'en' | 'hi' = 'en';

  openAboutModal(): void {
    this.isAboutModalOpen = true;
  }

  closeAboutModal(): void {
    this.isAboutModalOpen = false;
  }

  setAboutLangTab(lang: 'en' | 'hi'): void {
    this.aboutLangTab = lang;
  }

  // Text Chat Flow Modal State
  isTextFlowModalOpen: boolean = false;
  textFlowLangTab: 'en' | 'hi' = 'en';

  openTextFlowModal(): void {
    this.isTextFlowModalOpen = true;
    this.textFlowLangTab = this.selectedLanguage === 'hi' ? 'hi' : 'en';
  }

  closeTextFlowModal(): void {
    this.isTextFlowModalOpen = false;
  }

  setTextFlowLangTab(lang: 'en' | 'hi'): void {
    this.textFlowLangTab = lang;
  }

  // Audio / Voice Flow Modal State
  isAudioFlowModalOpen: boolean = false;
  audioFlowLangTab: 'en' | 'hi' = 'en';

  openAudioFlowModal(): void {
    this.isAudioFlowModalOpen = true;
    this.audioFlowLangTab = this.selectedLanguage === 'hi' ? 'hi' : 'en';
  }

  closeAudioFlowModal(): void {
    this.isAudioFlowModalOpen = false;
  }

  setAudioFlowLangTab(lang: 'en' | 'hi'): void {
    this.audioFlowLangTab = lang;
  }

  // 100+ Questions Modal State
  isQuestionsModalOpen: boolean = false;
  selectedCategory: string = 'All';
  questionSearchTerm: string = '';
  questionCategories: string[] = [
    'All',
    'Divisions & Districts',
    'Tehsils & Blocks',
    'Villages & Panchayats',
    'Urban Bodies & Wards',
    'Pincodes & Postal',
    'Officials & Governance',
    'Hindi / हिंदी प्रश्न',
    'Out-of-Scope Guardrails'
  ];

  // Curated 101 Example Questions
  allQuestions: ExampleQuestion[] = [
    // 1. Divisions & Districts (15)
    { id: 1, category: "Divisions & Districts", question: "What are the 10 administrative divisions of Rajasthan?", tag: "State / Division" },
    { id: 2, category: "Divisions & Districts", question: "Which division does Balotra district belong to?", tag: "District Mapping" },
    { id: 3, category: "Divisions & Districts", question: "What is the administrative hierarchy of Jaipur district?", tag: "District Lineage" },
    { id: 4, category: "Divisions & Districts", question: "Which division does Didwana-Kuchaman belong to?", tag: "New District" },
    { id: 5, category: "Divisions & Districts", question: "How many districts are in Jodhpur division?", tag: "Division Count" },
    { id: 6, category: "Divisions & Districts", question: "Details of Kotputli-Behror district and its division.", tag: "New District" },
    { id: 7, category: "Divisions & Districts", question: "List all districts under Kota division.", tag: "Division Roster" },
    { id: 8, category: "Divisions & Districts", question: "Which division does Anupgarh district come under?", tag: "District Mapping" },
    { id: 9, category: "Divisions & Districts", question: "What division administers Beawar district?", tag: "District Mapping" },
    { id: 10, category: "Divisions & Districts", question: "Details of Phalodi district collectorate and division.", tag: "Collectorate" },
    { id: 11, category: "Divisions & Districts", question: "Which division does Khairthal-Tijara district belong to?", tag: "District Mapping" },
    { id: 12, category: "Divisions & Districts", question: "List all districts under Udaipur division.", tag: "Division Roster" },
    { id: 13, category: "Divisions & Districts", question: "What division does Dudu district fall under?", tag: "Smallest District" },
    { id: 14, category: "Divisions & Districts", question: "Who is the divisional commissioner of Ajmer division?", tag: "Commissionerate" },
    { id: 15, category: "Divisions & Districts", question: "Which division does Shahpura district belong to?", tag: "District Mapping" },

    // 2. Tehsils & Blocks (15)
    { id: 16, category: "Tehsils & Blocks", question: "Administrative lineage of Sanganer tehsil.", tag: "Tehsil Lineage" },
    { id: 17, category: "Tehsils & Blocks", question: "Who heads Sanganer tehsil and panchayat samiti?", tag: "Tehsildar & BDO" },
    { id: 18, category: "Tehsils & Blocks", question: "What is the sub-division and district of Amber tehsil?", tag: "Sub-Division" },
    { id: 19, category: "Tehsils & Blocks", question: "Details of Bassi tehsil and block.", tag: "Tehsil Details" },
    { id: 20, category: "Tehsils & Blocks", question: "What sub-division does Chaksu tehsil belong to?", tag: "Sub-Division" },
    { id: 21, category: "Tehsils & Blocks", question: "Who is the Tehsildar and BDO for Jamwa Ramgarh?", tag: "Authority" },
    { id: 22, category: "Tehsils & Blocks", question: "What is the administrative hierarchy of Kotputli tehsil?", tag: "Hierarchy" },
    { id: 23, category: "Tehsils & Blocks", question: "Details of Dudu tehsil and panchayat samiti.", tag: "Panchayat Samiti" },
    { id: 24, category: "Tehsils & Blocks", question: "What block and tehsil covers Shahpura, Jaipur?", tag: "Block Lineage" },
    { id: 25, category: "Tehsils & Blocks", question: "Administrative details of Phulera tehsil.", tag: "Tehsil Info" },
    { id: 26, category: "Tehsils & Blocks", question: "Details of Viratnagar tehsil and sub-division.", tag: "Sub-Division" },
    { id: 27, category: "Tehsils & Blocks", question: "What is the lineage of Kishangarh Renwal tehsil?", tag: "Lineage" },
    { id: 28, category: "Tehsils & Blocks", question: "Who is the administrative head of Jodhpur tehsil?", tag: "Tehsildar" },
    { id: 29, category: "Tehsils & Blocks", question: "Details of Luni tehsil and panchayat samiti.", tag: "Panchayat Samiti" },
    { id: 30, category: "Tehsils & Blocks", question: "Administrative lineage of Osian tehsil.", tag: "Tehsil Lineage" },

    // 3. Villages & Panchayats (15)
    { id: 31, category: "Villages & Panchayats", question: "What is the administrative lineage of Muhana village?", tag: "Village Lineage" },
    { id: 32, category: "Villages & Panchayats", question: "Who is the Sarpanch and Patwari of Muhana?", tag: "Village Officials" },
    { id: 33, category: "Villages & Panchayats", question: "What is the Gram Panchayat and Patwar Circle of Bagru village?", tag: "Gram Panchayat" },
    { id: 34, category: "Villages & Panchayats", question: "Administrative hierarchy of Bilwa village.", tag: "Village Lineage" },
    { id: 35, category: "Villages & Panchayats", question: "Details of Watika village and gram panchayat.", tag: "Panchayat Info" },
    { id: 36, category: "Villages & Panchayats", question: "Administrative lineage of Chomu village.", tag: "Village Lineage" },
    { id: 37, category: "Villages & Panchayats", question: "What tehsil and block does Goner village fall under?", tag: "Tehsil Mapping" },
    { id: 38, category: "Villages & Panchayats", question: "Lineage of Achrol village in Jaipur.", tag: "Lineage" },
    { id: 39, category: "Villages & Panchayats", question: "Details of Bassi village gram panchayat.", tag: "Gram Panchayat" },
    { id: 40, category: "Villages & Panchayats", question: "Who heads the gram panchayat of Bhanpur Kalan?", tag: "Sarpanch" },
    { id: 41, category: "Villages & Panchayats", question: "Administrative details of Kukas village.", tag: "Village Info" },
    { id: 42, category: "Villages & Panchayats", question: "What patwar circle covers Kanota village?", tag: "Patwar Circle" },
    { id: 43, category: "Villages & Panchayats", question: "Details of village Mohanpura in Sanganer.", tag: "Village Mapping" },
    { id: 44, category: "Villages & Panchayats", question: "What is the administrative hierarchy of village Dantli?", tag: "Hierarchy" },
    { id: 45, category: "Villages & Panchayats", question: "Lineage of village Luniyawas and its patwar circle.", tag: "Patwar Circle" },

    // 4. Urban Bodies & Wards (12)
    { id: 46, category: "Urban Bodies & Wards", question: "What urban local body covers Malviya Nagar, Jaipur?", tag: "ULB Coverage" },
    { id: 47, category: "Urban Bodies & Wards", question: "Details of Jaipur Greater Municipal Corporation.", tag: "Nagar Nigam" },
    { id: 48, category: "Urban Bodies & Wards", question: "Details of Jaipur Heritage Municipal Corporation.", tag: "Nagar Nigam" },
    { id: 49, category: "Urban Bodies & Wards", question: "What urban body governs Sanganer town?", tag: "Municipal Body" },
    { id: 50, category: "Urban Bodies & Wards", question: "Details of Bagru Municipal Board (Nagar Palika).", tag: "Nagar Palika" },
    { id: 51, category: "Urban Bodies & Wards", question: "What is the urban local body type of Chomu?", tag: "ULB Classification" },
    { id: 52, category: "Urban Bodies & Wards", question: "Details of Shahpura Nagar Palika in Jaipur.", tag: "Nagar Palika" },
    { id: 53, category: "Urban Bodies & Wards", question: "What municipal corporation administers Jodhpur city?", tag: "City Governance" },
    { id: 54, category: "Urban Bodies & Wards", question: "Details of Kota Municipal Corporation (North and South).", tag: "Municipal Corp" },
    { id: 55, category: "Urban Bodies & Wards", question: "What urban local body covers Ajmer city?", tag: "Nagar Nigam" },
    { id: 56, category: "Urban Bodies & Wards", question: "Details of Udaipur Municipal Corporation (Nagar Nigam).", tag: "Municipal Corp" },
    { id: 57, category: "Urban Bodies & Wards", question: "What urban body administers Bikaner municipal area?", tag: "City Administration" },

    // 5. Pincodes & Postal (12)
    { id: 58, category: "Pincodes & Postal", question: "Details of pincode 302029.", tag: "Pincode Lineage" },
    { id: 59, category: "Pincodes & Postal", question: "What administrative hierarchy covers pincode 302001?", tag: "Postal Hierarchy" },
    { id: 60, category: "Pincodes & Postal", question: "Which district and tehsil does pincode 302015 belong to?", tag: "Pincode Mapping" },
    { id: 61, category: "Pincodes & Postal", question: "Administrative lineage of pincode 302002.", tag: "Lineage" },
    { id: 62, category: "Pincodes & Postal", question: "Details of pincode 302017 (Malviya Nagar).", tag: "Postal Details" },
    { id: 63, category: "Pincodes & Postal", question: "What area and tehsil is covered under pincode 302020?", tag: "Area Mapping" },
    { id: 64, category: "Pincodes & Postal", question: "Details of pincode 302028 (Pratap Nagar).", tag: "Postal Lineage" },
    { id: 65, category: "Pincodes & Postal", question: "What administrative division covers pincode 302012?", tag: "Division Mapping" },
    { id: 66, category: "Pincodes & Postal", question: "Details of pincode 302033 (Sanganer area).", tag: "Postal Code" },
    { id: 67, category: "Pincodes & Postal", question: "Which tehsil does pincode 303007 belong to?", tag: "Tehsil Postal" },
    { id: 68, category: "Pincodes & Postal", question: "Details of pincode 303103 (Chomu).", tag: "Postal Details" },
    { id: 69, category: "Pincodes & Postal", question: "What area and block does pincode 303901 cover?", tag: "Block Postal" },

    // 6. Officials & Governance (12)
    { id: 70, category: "Officials & Governance", question: "Who is the District Collector and Zila Pramukh of Jaipur?", tag: "District Heads" },
    { id: 71, category: "Officials & Governance", question: "Who heads the Rajasthan State Secretariat?", tag: "Chief Secretary" },
    { id: 72, category: "Officials & Governance", question: "What is the role and jurisdiction of a Sub-Divisional Magistrate (SDM)?", tag: "SDM Role" },
    { id: 73, category: "Officials & Governance", question: "Who is the Divisional Commissioner of Jaipur Division?", tag: "Commissioner" },
    { id: 74, category: "Officials & Governance", question: "What are the duties of a Tehsildar vs a Block Development Officer (BDO)?", tag: "Tehsildar & BDO" },
    { id: 75, category: "Officials & Governance", question: "Who is the administrative head of a Gram Panchayat?", tag: "Sarpanch" },
    { id: 76, category: "Officials & Governance", question: "What does a Patwari do in a Patwar Circle?", tag: "Revenue Official" },
    { id: 77, category: "Officials & Governance", question: "Who heads the Zila Parishad at the district level?", tag: "Zila Pramukh" },
    { id: 78, category: "Officials & Governance", question: "What is the administrative difference between Nagar Nigam and Nagar Palika?", tag: "ULB Hierarchy" },
    { id: 79, category: "Officials & Governance", question: "What official authority manages law and order in a Sub-Division?", tag: "Sub-Division" },
    { id: 80, category: "Officials & Governance", question: "Who heads the municipal corporation (Mayor vs Commissioner)?", tag: "Urban Authority" },
    { id: 81, category: "Officials & Governance", question: "What authority is responsible for land revenue records in a Tehsil?", tag: "Tehsil Authority" },

    // 7. Hindi / हिंदी प्रश्न (12)
    { id: 82, category: "Hindi / हिंदी प्रश्न", question: "मुहाना गांव की प्रशासनिक व राजस्व वंशावली क्या है?", tag: "ग्राम वंशावली" },
    { id: 83, category: "Hindi / हिंदी प्रश्न", question: "बालोतरा जिला किस संभाग के अंतर्गत आता है?", tag: "संभाग मैपिंग" },
    { id: 84, category: "Hindi / हिंदी प्रश्न", question: "राजस्थान के सभी 10 संभागों के नाम बताएं।", tag: "संभाग सूची" },
    { id: 85, category: "Hindi / हिंदी प्रश्न", question: "सांगानेर तहसील किस उपखंड और जिले में है?", tag: "तहसील व उपखंड" },
    { id: 86, category: "Hindi / हिंदी प्रश्न", question: "पिनकोड 302029 का प्रशासनिक विवरण क्या है?", tag: "पिनकोड विवरण" },
    { id: 87, category: "Hindi / हिंदी प्रश्न", question: "जयपुर ग्रेटर नगर निगम के अधिकार क्षेत्र में कौन से क्षेत्र आते हैं?", tag: "नगर निगम" },
    { id: 88, category: "Hindi / हिंदी प्रश्न", question: "बगरू ग्राम पंचायत और पटवार वृत्त का विवरण क्या है?", tag: "पटवार वृत्त" },
    { id: 89, category: "Hindi / हिंदी प्रश्न", question: "डीडवाना-कुचामन जिले का संभाग कौन सा है?", tag: "नया जिला" },
    { id: 90, category: "Hindi / हिंदी प्रश्न", question: "राजस्थान में कुल कितने जिले और संभाग हैं?", tag: "सांख्यिकी" },
    { id: 91, category: "Hindi / हिंदी प्रश्न", question: "ब्यावर जिला किस संभाग में आता है?", tag: "जिला संभाग" },
    { id: 92, category: "Hindi / हिंदी प्रश्न", question: "ग्राम पंचायत का मुखिया कौन होता है?", tag: "सरपंच" },
    { id: 93, category: "Hindi / हिंदी प्रश्न", question: "अनूपगढ़ जिले का प्रशासनिक पदानुक्रम क्या है?", tag: "पदानुक्रम" },

    // 8. Out-of-Scope Guardrails (8)
    { id: 94, category: "Out-of-Scope Guardrails", question: "Write python code for sorting an array", tag: "Guardrail (Code)" },
    { id: 95, category: "Out-of-Scope Guardrails", question: "What is the weather in Jaipur today?", tag: "Guardrail (Weather)" },
    { id: 96, category: "Out-of-Scope Guardrails", question: "Who won the cricket match yesterday?", tag: "Guardrail (Sports)" },
    { id: 97, category: "Out-of-Scope Guardrails", question: "Explain how to invest in cryptocurrency", tag: "Guardrail (Finance)" },
    { id: 98, category: "Out-of-Scope Guardrails", question: "What is the latest movie release this week?", tag: "Guardrail (Cinema)" },
    { id: 99, category: "Out-of-Scope Guardrails", question: "Write an essay on global warming", tag: "Guardrail (Essay)" },
    { id: 100, category: "Out-of-Scope Guardrails", question: "Tell me a joke about programming", tag: "Guardrail (Joke)" },
    { id: 101, category: "Out-of-Scope Guardrails", question: "What is the Rajasthan government helpline number?", tag: "Helpline Lookup" }
  ];

  copiedMessageId: string | null = null;

  // --- WhatsApp-Style Inactivity Privacy Shield (Req 7 & Activity Enhancement) ---
  autoHideMinutes: number = 2; // User-selectable: 0 (Off/Manual), 1, 2, 5
  inactivitySecondsRemaining: number = 120; // 2 minutes default
  isChatHidden: boolean = false;
  private inactivityInterval: any = null;
  private lastActivityThrottle: number = 0;
  private manualHideUntil: number = 0;
  private readonly activityEvents: string[] = [
    'mousemove',
    'pointermove',
    'mousedown',
    'click',
    'keydown',
    'touchstart',
    'pointerdown',
    'wheel',
    'scroll'
  ];
  private activityListener = () => this.onUserActivity();

  // --- User Auth & Profile Modal (Req 8 + Location & Map Picker) ---
  isUserAuthModalOpen: boolean = false;
  userAuthTab: 'login' | 'register' | 'profile' = 'login';
  userLoginForm = { username: '', password: '' };
  userRegisterForm = { name: '', username: '', phone: '', email: '', password: '', preferred_language: 'en' };
  userProfileForm = {
    name: '',
    phone: '',
    email: '',
    pincode: '',
    location_label: '',
    lat: 26.9124,
    lon: 75.7873,
    preferred_language: 'en'
  };
  userAuthNotice: string = '';
  isUserAuthLoading: boolean = false;

  // --- Interactive Map & Location Picker ---
  isMapPickerOpen: boolean = false;
  mapSelectedLat: number = 26.9124;
  mapSelectedLon: number = 75.7873;
  isMapGeocoding: boolean = false;
  mapGeocodeNotice: string = '';
  mapFoundPincode: string = '';
  mapFoundLocation: string = '';

  readonly rajasthanPresets = [
    { name: 'Jaipur (Capital)', pincode: '302001', district: 'Jaipur', division: 'Jaipur', lat: 26.9124, lon: 75.7873 },
    { name: 'Muhana (Sanganer)', pincode: '302029', district: 'Jaipur', division: 'Jaipur', lat: 26.8016, lon: 75.7483 },
    { name: 'Jodhpur (Sun City)', pincode: '342001', district: 'Jodhpur', division: 'Jodhpur', lat: 26.2389, lon: 73.0243 },
    { name: 'Kota (Coaching Hub)', pincode: '324001', district: 'Kota', division: 'Kota', lat: 25.2138, lon: 75.8648 },
    { name: 'Udaipur (City of Lakes)', pincode: '313001', district: 'Udaipur', division: 'Udaipur', lat: 24.5854, lon: 73.7125 },
    { name: 'Bikaner (Thar Desert)', pincode: '334001', district: 'Bikaner', division: 'Bikaner', lat: 28.0229, lon: 73.3119 },
    { name: 'Ajmer (Holy Shrine)', pincode: '305001', district: 'Ajmer', division: 'Ajmer', lat: 26.4499, lon: 74.6399 },
    { name: 'Balotra (New District)', pincode: '344022', district: 'Balotra', division: 'Jodhpur', lat: 25.8346, lon: 72.2407 },
    { name: 'Sikar (Shekhawati)', pincode: '332001', district: 'Sikar', division: 'Sikar', lat: 27.6094, lon: 75.1398 },
    { name: 'Bharatpur (Brij Bhoomi)', pincode: '321001', district: 'Bharatpur', division: 'Bharatpur', lat: 27.2152, lon: 77.5030 }
  ];

  // --- AI Governance Modal (India & Rajasthan) ---
  isAiGovernanceModalOpen: boolean = false;
  aiGovernanceTab: 'national' | 'rajasthan' | 'audit' = 'national';

  // --- First-Time Greeting & Respectful Name Capture (Req 9) ---
  isAwaitingName: boolean = true;
  hasCapturedName: boolean = false;

  // --- Smart Chat Scroll State (only auto-scroll on new messages when not scrolled up) ---
  userScrolledUp: boolean = false;
  private pendingScrollToBottom: boolean = false;

  constructor(
    public chatService: ChatService,
    public auth: AuthService,
    public userService: UserService,
    private sanitizer: DomSanitizer,
    private router: Router
  ) {}

  onBrandClick(event?: Event): void {
    if (event) {
      event.preventDefault();
    }
    this.isSidebarOpen = false;
    this.isQuestionsModalOpen = false;
    this.isAboutModalOpen = false;
    this.isTextFlowModalOpen = false;
    this.isAudioFlowModalOpen = false;
    this.isUserAuthModalOpen = false;
    if (this.isVoiceAgentOpen) {
      this.closeVoiceAgent();
    }
    if (this.isChatHidden) {
      this.isChatHidden = false;
      this.resetInactivityTimer();
    }
    this.router.navigate(['/']);
  }

  setViewMode(msg: ChatMessage, mode: 'preview' | 'raw'): void {
    msg.viewMode = mode;
  }

  getAgentTypingLabel(): string {
    if (this.selectedLanguage === 'hi') {
      return 'एजेंट जैन टाइप कर रहे हैं...';
    }
    if (this.selectedLanguage === 'hinglish') {
      return "Agent Jain's type kar rahe hain...";
    }
    return "Agent Jain's is typing...";
  }

  getAgentThinkingLabel(): string {
    if (this.selectedLanguage === 'hi') {
      return 'एजेंट जैन सोच रहे हैं और जवाब लिख रहे हैं...';
    }
    if (this.selectedLanguage === 'hinglish') {
      return "Agent Jain's soch rahe hain aur jawaab likh rahe hain...";
    }
    return "Agent Jain's is thinking & typing...";
  }

  copyToClipboard(text: string, msgId: string): void {
    if (navigator && navigator.clipboard) {
      navigator.clipboard.writeText(text);
    }
    this.copiedMessageId = msgId;
    setTimeout(() => {
      if (this.copiedMessageId === msgId) {
        this.copiedMessageId = null;
      }
    }, 2000);
  }

  renderMarkdown(content: string): SafeHtml {
    if (!content) return '';

    let text = content;

    // 1. Escape HTML special characters
    text = text
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');

    // Strip duplicate "Next Expected Questions" / "अगले अपेक्षित प्रश्न" list from text body so it only shows as the interactive link chips below
    text = text.replace(
      /(?:\n+|^)(?:💡\s*)?(?:\*\*\s*)?(?:Next Expected Questions|अगले प्रश्न|अगले अपेक्षित प्रश्न)(?::)?(?:\s*\*\*)?:?\s*\n+(?:(?:\d+\.|\-|\*|➔)\s+[^\n]+\n*)+/gi,
      ''
    );
    text = text.replace(
      /(?:\n+|^)(?:💡\s*)?(?:\*\*\s*)?(?:Next Expected Questions|अगले प्रश्न|अगले अपेक्षित प्रश्न)(?::)?(?:\s*\*\*)?:?\s*$/gi,
      ''
    );

    // Strip "Hierarchy Path (Administrative Lineage) 6-Tier Master Path" / "Administrative Hierarchy Breadcrumb" box as requested
    text = text.replace(
      /(?:📌\s*)?(?:\*\*\s*)?(?:Hierarchy Path|Administrative Hierarchy Breadcrumb|पदानुक्रम मार्ग\s*(?:\(Hierarchy Path\))?|पदानुक्रम मार्ग)(?::)?(?:\s*\*\*)?:?\s*\n+(?:`([^`\n]+)`|([^\n💡🏛️#\r]+(?:➔|->)[^\n💡🏛️#\r]+))/gi,
      ''
    );

    // 3. Governance & Administrative Authority Section
    text = text.replace(
      /(?:🏛️\s*)?(?:\*\*\s*)?(Governance & Administrative Authority|Governance & Administrative Details|प्रशासनिक नियंत्रण एवं प्रमुख अधिकारी)(?::)?(?:\s*\*\*)?:?\s*\n+([^💡#\n]+(?:\n(?!💡|#|\n)[^\n]+)*)/gi,
      (_match, title, body) => {
        return `<div class="my-3.5 p-4 rounded-2xl bg-gradient-to-br from-slate-50 via-white to-slate-50/70 border border-slate-200 shadow-xs">
          <div class="flex items-center space-x-2 border-b border-slate-200/80 pb-2 mb-2.5">
            <span class="flex items-center justify-center w-6 h-6 rounded-lg bg-slate-200/80 text-slate-700 text-xs font-bold">🏛️</span>
            <span class="text-xs sm:text-sm font-black tracking-wide uppercase text-slate-900 underline decoration-slate-400 decoration-2 underline-offset-4">${title.trim()}</span>
          </div>
          <div class="text-xs sm:text-sm text-slate-700 leading-relaxed font-normal">${body.trim()}</div>
        </div>`;
      }
    );

    // 3b. Next Expected Questions Section Header
    text = text.replace(
      /(?:💡\s*)?(?:\*\*\s*)?(Next Expected Questions|अगले अपेक्षित प्रश्न(?:\s*\(Next Expected Questions\))?)(?::)?(?:\s*\*\*)?:?\s*\n+/gi,
      (_match, title) => {
        return `<div class="mt-4 mb-2 flex items-center space-x-2 border-b border-amber-200/80 pb-1.5">
          <span class="flex items-center justify-center w-5 h-5 rounded-md bg-amber-100 text-amber-800 text-xs font-bold">💡</span>
          <span class="text-xs font-black tracking-wide uppercase text-slate-900 underline decoration-amber-400 decoration-2 underline-offset-4">${title.trim()}</span>
        </div>`;
      }
    );

    // 4. Headings
    text = text.replace(/^### (.*$)/gim, '<h3 class="text-sm font-bold text-slate-900 mt-3 mb-1.5 flex items-center space-x-1.5"><span class="w-1.5 h-3.5 bg-orange-600 rounded-full inline-block"></span><span>$1</span></h3>');
    text = text.replace(/^#### (.*$)/gim, '<h4 class="text-xs font-bold text-slate-700 uppercase tracking-wider mt-2.5 mb-1">$1</h4>');

    // 5. Inline code
    text = text.replace(/`([^`]+)`/g, '<code class="px-2 py-0.5 rounded-md bg-orange-50 text-orange-950 font-mono text-xs border border-orange-200/80 font-bold">$1</code>');

    // 6. Bold & Asterisk Stripping
    text = text.replace(/\*\*([^*]+)\*\*/g, '<strong class="font-bold text-slate-900 underline decoration-orange-300 decoration-1 underline-offset-2">$1</strong>');
    text = text.replace(/\*\*/g, '');

    // 7. Italic
    text = text.replace(/\*([^*]+)\*/g, '<em class="italic text-slate-800">$1</em>');

    // 8. Markdown Links (allow strictly https, http, and tel schemes to block javascript:/data: XSS)
    text = text.replace(/\[([^\]]+)\]\(([^)]+)\)/g, (_match, label: string, rawUrl: string) => {
      const trimmed = (rawUrl || '').trim();
      const safeUrl = /^(https?:\/\/|tel:)/i.test(trimmed) ? trimmed.replace(/"/g, '&quot;') : '#';
      if (safeUrl === '#') {
        return label;
      }
      return `<a href="${safeUrl}" class="text-orange-600 font-bold hover:underline inline-flex items-center space-x-0.5" target="_blank" rel="noopener noreferrer"><span>${label}</span></a>`;
    });

    // 9. Numbered lists
    text = text.replace(/^(\d+)\.\s+(.*$)/gim, '<div class="flex items-start space-x-2 my-1 pl-1"><span class="w-4 h-4 rounded-full bg-orange-100 text-orange-800 text-[10px] font-extrabold flex items-center justify-center shrink-0 mt-0.5">$1</span><span class="text-xs sm:text-sm text-slate-800 leading-relaxed">$2</span></div>');

    // 10. Bullet lists
    text = text.replace(/^[•\-\*]\s+(.*$)/gim, '<div class="flex items-start space-x-2 my-1 pl-1"><span class="text-orange-500 font-bold text-xs mt-0.5">•</span><span class="text-xs sm:text-sm text-slate-800 leading-relaxed">$1</span></div>');

    // 11. Paragraphs
    const paragraphs = text.split(/\n{2,}/);
    const html = paragraphs
      .map(p => {
        const trimmed = p.trim();
        if (!trimmed) return '';
        if (trimmed.startsWith('<div') || trimmed.startsWith('<h3') || trimmed.startsWith('<h4')) {
          return trimmed;
        }
        return `<p class="mb-2 leading-relaxed text-xs sm:text-sm text-slate-800">${trimmed.replace(/\n/g, '<br/>')}</p>`;
      })
      .join('');

    return this.sanitizer.bypassSecurityTrustHtml(html);
  }

  ngOnInit(): void {
    this.initFontSize();
    this.initInactivityTimer();
    this.loadCapabilities();
    this.loadMcpStatus();
    this.loadExampleQuestions();
    this.detectUserLocation(false);
  }

  detectUserLocation(manualClick: boolean = false): void {
    if (typeof navigator === 'undefined' || !('geolocation' in navigator)) {
      if (manualClick) {
        this.locationNotice = 'Browser location is unavailable on this device.';
      }
      return;
    }
    if (this.isLocatingUser) return;

    this.isLocatingUser = true;
    this.locationNotice = '';

    navigator.geolocation.getCurrentPosition(
      (position) => {
        const lat = position.coords.latitude;
        const lon = position.coords.longitude;
        this.chatService.reverseGeocode(lat, lon).subscribe({
          next: (res) => {
            this.isLocatingUser = false;
            if (res && res.status === 'ok') {
              this.detectedLocationLabel = res.display_label || '';
              this.detectedPincode = res.pincode || '';
              if (Array.isArray(res.quick_questions) && res.quick_questions.length > 0) {
                this.quickChips = res.quick_questions;
              }
            } else if (manualClick) {
              this.locationNotice = 'Could not resolve your address/pincode right now.';
            }
          },
          error: () => {
            this.isLocatingUser = false;
            if (manualClick) {
              this.locationNotice = 'Location lookup service unavailable right now.';
            }
          }
        });
      },
      (err) => {
        this.isLocatingUser = false;
        if (err?.code === 1) {
          this.locationNotice = 'Location permission denied. Allow browser location & click to retry.';
        } else if (manualClick) {
          this.locationNotice = 'Unable to retrieve your GPS coordinates.';
        }
      },
      { enableHighAccuracy: false, timeout: 8000, maximumAge: 300000 }
    );
  }

  loadMcpStatus(): void {
    this.chatService.getMcpStatus().subscribe({
      next: (res) => {
        this.mcpStatus = res;
      },
      error: () => {
        this.mcpStatus = null;
      }
    });
  }

  ngOnDestroy(): void {
    if (this.inactivityInterval) {
      clearInterval(this.inactivityInterval);
    }
    if (typeof window !== 'undefined') {
      this.activityEvents.forEach((evt) => {
        window.removeEventListener(evt, this.activityListener, true);
        window.removeEventListener(evt, this.activityListener, false);
      });
    }
  }

  // --- WhatsApp-Style Inactivity Privacy Shield Methods (Req 7 & Activity Tracking) ---
  private initInactivityTimer(): void {
    if (typeof window !== 'undefined') {
      const savedMins = Number(localStorage.getItem('rajmaster_chat_autohide_minutes'));
      if ([0, 1, 2, 5].includes(savedMins)) {
        this.autoHideMinutes = savedMins;
      }
      this.activityEvents.forEach((evt) => {
        window.addEventListener(evt, this.activityListener, { passive: true, capture: true });
      });
    }

    this.inactivitySecondsRemaining = this.autoHideMinutes > 0 ? this.autoHideMinutes * 60 : 120;
    this.isChatHidden = false;

    if (this.inactivityInterval) {
      clearInterval(this.inactivityInterval);
    }

    this.inactivityInterval = setInterval(() => {
      if (!this.isChatHidden && this.autoHideMinutes > 0 && this.inactivitySecondsRemaining > 0) {
        this.inactivitySecondsRemaining--;
        if (this.inactivitySecondsRemaining === 0) {
          this.isChatHidden = true; // Auto-hide chat after inactivity timeout
        }
      }
    }, 1000);
  }

  setAutoHideMinutes(mins: number): void {
    const valid = [0, 1, 2, 5].includes(mins) ? mins : 2;
    this.autoHideMinutes = valid;
    if (typeof window !== 'undefined') {
      localStorage.setItem('rajmaster_chat_autohide_minutes', String(valid));
    }
    this.inactivitySecondsRemaining = valid > 0 ? valid * 60 : 120;
  }

  onUserActivity(): void {
    const now = Date.now();
    // Do not auto-unhide if user just clicked the manual "Hide Chat" button within the last 1.2s
    if (now < this.manualHideUntil) {
      return;
    }

    // Moving mouse or clicking actively unhides the chat if obscured
    if (this.isChatHidden) {
      this.isChatHidden = false;
    }

    // Throttle resetting the inactivity seconds remaining counter to once every 200ms
    if (now - this.lastActivityThrottle < 200) {
      return;
    }
    this.lastActivityThrottle = now;

    if (this.autoHideMinutes > 0) {
      this.inactivitySecondsRemaining = this.autoHideMinutes * 60;
    }
  }

  toggleChatPrivacy(): void {
    if (!this.isChatHidden) {
      this.manualHideUntil = Date.now() + 1200;
      this.isChatHidden = true;
    } else {
      this.isChatHidden = false;
      this.inactivitySecondsRemaining = this.autoHideMinutes > 0 ? this.autoHideMinutes * 60 : 120;
    }
  }

  hideChatNow(): void {
    this.manualHideUntil = Date.now() + 1200;
    this.isChatHidden = true;
  }

  revealChat(): void {
    this.isChatHidden = false;
    this.inactivitySecondsRemaining = this.autoHideMinutes > 0 ? this.autoHideMinutes * 60 : 120;
  }

  get formattedInactivityTime(): string {
    if (this.autoHideMinutes === 0) {
      return 'Manual';
    }
    const mins = Math.floor(this.inactivitySecondsRemaining / 60);
    const secs = this.inactivitySecondsRemaining % 60;
    return `${mins}:${secs < 10 ? '0' : ''}${secs}`;
  }

  // --- User Auth & Profile Modal Methods (Req 8 + Location & Map Picker) ---
  openUserAuthModal(tab: 'login' | 'register' | 'profile' = 'login'): void {
    this.userAuthNotice = '';
    const current = this.userService.currentUser();
    const guestLoc = this.userService.getStoredGuestLocation();

    if (this.userService.isLoggedIn() && current) {
      this.userAuthTab = 'profile';
      if (tab === 'login' || tab === 'register') {
        this.userAuthNotice = `User "${current.name || current.username}" is already logged in. Please sign out first to log in another user.`;
      }
      this.userProfileForm = {
        name: current.name || '',
        phone: current.phone || '',
        email: current.email || '',
        pincode: current.pincode || this.detectedPincode || '',
        location_label: current.location_label || this.detectedLocationLabel || '',
        lat: current.lat || 26.9124,
        lon: current.lon || 75.7873,
        preferred_language: current.preferred_language || 'en'
      };
    } else {
      this.userAuthTab = tab;
      this.userProfileForm = {
        name: this.userService.guestName() || '',
        phone: '',
        email: '',
        pincode: guestLoc?.pincode || this.detectedPincode || '',
        location_label: guestLoc?.location_label || this.detectedLocationLabel || '',
        lat: guestLoc?.lat || 26.9124,
        lon: guestLoc?.lon || 75.7873,
        preferred_language: this.selectedLanguage || 'en'
      };
    }
    this.isUserAuthModalOpen = true;
  }

  closeUserAuthModal(): void {
    this.isUserAuthModalOpen = false;
    this.userAuthNotice = '';
    this.isMapPickerOpen = false;
  }

  setUserAuthTab(tab: 'login' | 'register' | 'profile'): void {
    this.userAuthTab = tab;
    this.userAuthNotice = '';
  }

  private extractAuthError(err: any, fallback: string): string {
    if (!err) return fallback;
    const detail = err.error?.detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      return detail.map((d: any) => d?.msg || JSON.stringify(d)).join('; ');
    }
    if (err.status === 0) {
      return 'Cannot reach backend server. Ensure FastAPI is running on port 8000.';
    }
    return err.message || fallback;
  }

  onUserLogin(): void {
    if (this.userService.isLoggedIn()) {
      const cur = this.userService.currentUser();
      this.userAuthTab = 'profile';
      this.userAuthNotice = `User "${cur?.name || cur?.username}" is already logged in. Sign out first to switch accounts.`;
      return;
    }
    if (!this.userLoginForm.username.trim() || !this.userLoginForm.password.trim()) {
      this.userAuthNotice = 'Please enter both username and password.';
      return;
    }
    this.isUserAuthLoading = true;
    this.userAuthNotice = 'Signing in...';
    this.userService.login(this.userLoginForm.username.trim(), this.userLoginForm.password).subscribe({
      next: (res) => {
        this.isUserAuthLoading = false;
        this.userLoginForm.password = '';
        this.userProfileForm = {
          name: res.user.name || '',
          phone: res.user.phone || '',
          email: res.user.email || '',
          pincode: res.user.pincode || this.detectedPincode || '',
          location_label: res.user.location_label || this.detectedLocationLabel || '',
          lat: res.user.lat || 26.9124,
          lon: res.user.lon || 75.7873,
          preferred_language: res.user.preferred_language || 'en'
        };
        if (res.user.pincode) this.detectedPincode = res.user.pincode;
        if (res.user.location_label) this.detectedLocationLabel = res.user.location_label;
        this.updateQuickChipsForLocation(res.user.pincode, res.user.location_label);
        this.userAuthNotice = `✓ Welcome back, ${res.user.name || res.user.username} ji!`;
        this.updateGreetingForUser(res.user.name);
        setTimeout(() => this.closeUserAuthModal(), 900);
      },
      error: (err) => {
        this.isUserAuthLoading = false;
        this.userAuthNotice = 'Login error: ' + this.extractAuthError(err, 'Invalid username or password.');
      }
    });
  }

  onUserRegister(): void {
    if (this.userService.isLoggedIn()) {
      const cur = this.userService.currentUser();
      this.userAuthTab = 'profile';
      this.userAuthNotice = `User "${cur?.name || cur?.username}" is already logged in. Sign out first to register another user.`;
      return;
    }
    if (!this.userRegisterForm.name.trim() || !this.userRegisterForm.username.trim()) {
      this.userAuthNotice = 'Please enter your full name and a username / mobile.';
      return;
    }
    if (!this.userRegisterForm.password || this.userRegisterForm.password.trim().length < 4) {
      this.userAuthNotice = 'Please create a password of at least 4 characters.';
      return;
    }
    this.isUserAuthLoading = true;
    this.userAuthNotice = 'Creating user profile...';
    this.userService.register(this.userRegisterForm).subscribe({
      next: (res) => {
        this.isUserAuthLoading = false;
        this.userRegisterForm.password = '';
        this.userProfileForm = {
          name: res.user.name || '',
          phone: res.user.phone || '',
          email: res.user.email || '',
          pincode: res.user.pincode || this.detectedPincode || '',
          location_label: res.user.location_label || this.detectedLocationLabel || '',
          lat: res.user.lat || 26.9124,
          lon: res.user.lon || 75.7873,
          preferred_language: res.user.preferred_language || 'en'
        };
        this.userAuthNotice = `✓ Profile created successfully! Welcome, ${res.user.name} ji!`;
        this.updateGreetingForUser(res.user.name);
        setTimeout(() => this.closeUserAuthModal(), 900);
      },
      error: (err) => {
        this.isUserAuthLoading = false;
        this.userAuthNotice = 'Registration error: ' + this.extractAuthError(err, 'Registration failed.');
      }
    });
  }

  onUpdateUserProfile(): void {
    if (!this.userProfileForm.name.trim()) {
      this.userAuthNotice = 'Name cannot be empty.';
      return;
    }
    this.isUserAuthLoading = true;
    this.userAuthNotice = 'Saving profile & location preferences...';

    if (this.userProfileForm.pincode) {
      this.detectedPincode = this.userProfileForm.pincode;
    }
    if (this.userProfileForm.location_label) {
      this.detectedLocationLabel = this.userProfileForm.location_label;
    }
    this.updateQuickChipsForLocation(this.userProfileForm.pincode, this.userProfileForm.location_label);

    if (this.userService.isLoggedIn()) {
      this.userService.updateProfile(this.userProfileForm).subscribe({
        next: (res) => {
          this.isUserAuthLoading = false;
          this.userAuthNotice = '✓ Profile & Pincode saved successfully!';
          setTimeout(() => this.closeUserAuthModal(), 900);
        },
        error: (err) => {
          this.isUserAuthLoading = false;
          this.userAuthNotice = 'Update error: ' + this.extractAuthError(err, 'Could not update profile.');
        }
      });
    } else {
      this.userService.setUserName(this.userProfileForm.name);
      this.userService.setGuestLocation(
        this.userProfileForm.pincode,
        this.userProfileForm.location_label,
        this.userProfileForm.lat,
        this.userProfileForm.lon
      );
      this.isUserAuthLoading = false;
      this.userAuthNotice = '✓ Location & profile preferences saved!';
      setTimeout(() => this.closeUserAuthModal(), 900);
    }
  }

  onUserLogout(): void {
    this.userService.logout();
    this.userAuthTab = 'login';
    this.userAuthNotice = '';
    this.closeUserAuthModal();
  }

  onAdminLogout(): void {
    this.auth.logout();
  }

  // --- Map Picker & Pincode Resolution Methods ---
  toggleMapPicker(): void {
    this.isMapPickerOpen = !this.isMapPickerOpen;
    if (this.isMapPickerOpen) {
      if (this.userProfileForm.lat && this.userProfileForm.lon) {
        this.mapSelectedLat = this.userProfileForm.lat;
        this.mapSelectedLon = this.userProfileForm.lon;
      }
      this.mapFoundPincode = this.userProfileForm.pincode;
      this.mapFoundLocation = this.userProfileForm.location_label;
    }
  }

  selectRajasthanPreset(preset: any): void {
    this.mapSelectedLat = preset.lat;
    this.mapSelectedLon = preset.lon;
    this.mapFoundPincode = preset.pincode;
    this.mapFoundLocation = `${preset.name}, ${preset.district} (${preset.division} Division)`;
    this.userProfileForm.pincode = preset.pincode;
    this.userProfileForm.location_label = this.mapFoundLocation;
    this.userProfileForm.lat = preset.lat;
    this.userProfileForm.lon = preset.lon;
    this.mapGeocodeNotice = `✓ Selected ${preset.name} (PIN: ${preset.pincode})`;
  }

  onMapClick(event: MouseEvent): void {
    const target = event.currentTarget as HTMLElement;
    if (!target) return;
    const rect = target.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    const width = rect.width;
    const height = rect.height;

    // Rajasthan geographic bounds:
    // Longitude: 69.5°E to 78.5°E (span 9.0°)
    // Latitude: 30.5°N (top) to 23.0°N (bottom) (span 7.5°)
    const minLon = 69.5;
    const maxLon = 78.5;
    const minLat = 23.0;
    const maxLat = 30.5;

    const lon = minLon + (x / width) * (maxLon - minLon);
    const lat = maxLat - (y / height) * (maxLat - minLat);

    this.mapSelectedLat = parseFloat(lat.toFixed(4));
    this.mapSelectedLon = parseFloat(lon.toFixed(4));
    this.resolveMapCoordinates(this.mapSelectedLat, this.mapSelectedLon);
  }

  resolveMapCoordinates(lat: number, lon: number): void {
    this.isMapGeocoding = true;
    this.mapGeocodeNotice = 'Locating pincode and administrative area on map...';
    this.chatService.reverseGeocode(lat, lon).subscribe({
      next: (res) => {
        this.isMapGeocoding = false;
        if (res && res.status === 'ok') {
          const pin = res.pincode || '';
          const label = res.display_label || `${lat.toFixed(2)}°N, ${lon.toFixed(2)}°E`;
          this.mapFoundPincode = pin;
          this.mapFoundLocation = label;
          this.userProfileForm.pincode = pin;
          this.userProfileForm.location_label = label;
          this.userProfileForm.lat = lat;
          this.userProfileForm.lon = lon;
          this.mapGeocodeNotice = `✓ Located: ${label} ${pin ? '(PIN: ' + pin + ')' : ''}`;
        } else {
          this.mapGeocodeNotice = `Selected point: ${lat.toFixed(3)}°N, ${lon.toFixed(3)}°E`;
        }
      },
      error: () => {
        this.isMapGeocoding = false;
        this.mapGeocodeNotice = `Selected point: ${lat.toFixed(3)}°N, ${lon.toFixed(3)}°E`;
      }
    });
  }

  useGpsForMapPicker(): void {
    if (typeof navigator === 'undefined' || !('geolocation' in navigator)) {
      this.mapGeocodeNotice = 'GPS unavailable on this browser.';
      return;
    }
    this.isMapGeocoding = true;
    this.mapGeocodeNotice = 'Reading your exact GPS position...';
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const lat = parseFloat(pos.coords.latitude.toFixed(4));
        const lon = parseFloat(pos.coords.longitude.toFixed(4));
        this.mapSelectedLat = lat;
        this.mapSelectedLon = lon;
        this.resolveMapCoordinates(lat, lon);
      },
      () => {
        this.isMapGeocoding = false;
        this.mapGeocodeNotice = 'GPS permission denied or unavailable.';
      },
      { timeout: 8000 }
    );
  }

  applyMapLocation(): void {
    if (this.mapFoundPincode) {
      this.userProfileForm.pincode = this.mapFoundPincode;
      this.detectedPincode = this.mapFoundPincode;
    }
    if (this.mapFoundLocation) {
      this.userProfileForm.location_label = this.mapFoundLocation;
      this.detectedLocationLabel = this.mapFoundLocation;
    }
    this.userProfileForm.lat = this.mapSelectedLat;
    this.userProfileForm.lon = this.mapSelectedLon;

    if (!this.userService.isLoggedIn()) {
      this.userService.setGuestLocation(
        this.userProfileForm.pincode,
        this.userProfileForm.location_label,
        this.userProfileForm.lat,
        this.userProfileForm.lon
      );
    }
    this.updateQuickChipsForLocation(this.userProfileForm.pincode, this.userProfileForm.location_label);
    this.isMapPickerOpen = false;
  }

  updateQuickChipsForLocation(pincode?: string, label?: string): void {
    const chips: string[] = [];
    if (pincode) {
      chips.push(`Details of pincode ${pincode}`);
    }
    if (label) {
      chips.push(`Administrative hierarchy of ${label}`);
      chips.push(`Which tehsil and division cover ${label}?`);
    }
    for (const q of this.quickChips) {
      if (chips.length >= 6) break;
      if (!chips.includes(q)) chips.push(q);
    }
    this.quickChips = chips;
  }

  onPincodeInputChange(pin: string): void {
    const clean = (pin || '').trim();
    if (clean.length === 6 && /^\d{6}$/.test(clean)) {
      const match = this.rajasthanPresets.find(p => p.pincode === clean);
      if (match) {
        this.userProfileForm.location_label = `${match.name}, ${match.district}`;
        this.userProfileForm.lat = match.lat;
        this.userProfileForm.lon = match.lon;
        this.mapSelectedLat = match.lat;
        this.mapSelectedLon = match.lon;
        this.mapFoundPincode = match.pincode;
        this.mapFoundLocation = this.userProfileForm.location_label;
      }
    }
  }

  // --- AI Governance Modal Methods (Req 2) ---
  openAiGovernanceModal(): void {
    this.isAiGovernanceModalOpen = true;
  }

  closeAiGovernanceModal(): void {
    this.isAiGovernanceModalOpen = false;
  }

  setAiGovernanceTab(tab: 'national' | 'rajasthan' | 'audit'): void {
    this.aiGovernanceTab = tab;
  }

  // --- Respectful First-Time Greeting & Name Setup (Req 9) ---
  private setupInitialGreeting(customGreeting?: string): void {
    const user = this.userService.currentUser();
    const userName = (user?.name || this.userService.guestName() || '').trim();

    let greetingText = '';
    const learningNote = `\n\nℹ️ *For Learning Purpose Only: Dummy/sample entries in this portal are strictly for demonstrating knowledge and system architecture, not all live/complete official data.*`;
    if (userName) {
      this.isAwaitingName = false;
      this.hasCapturedName = true;
      greetingText = `नमस्ते **${userName} जी**! 🙏\n\nWelcome to this **Full-Stack AI & LLM Engineering Portfolio Showcase** (Demonstrating LangGraph, Multi-Cloud LLMs, Python FastAPI, and PostgreSQL Hierarchy).${learningNote}\n\nआप राजस्थान के किसी भी जिले, तहसील, उपखंड, गांव, नगरीय निकाय या 6-डिजिट पिनकोड के बारे में पूछ सकते हैं। How may I assist you today?`;
    } else {
      this.isAwaitingName = true;
      this.hasCapturedName = false;
      greetingText = `नमस्ते! 🙏\n\nWelcome to this **Full-Stack AI & LLM Architecture Portfolio Showcase** (Demonstrating LangGraph Multi-Agent Workflows, Multi-Cloud LLM Failovers, Python FastAPI, and PostgreSQL Vector RAG).${learningNote}\n\nबातचीत शुरू करने से पहले, क्या मैं आदरपूर्वक आपका **शुभ नाम** जान सकता हूँ? 🙏\n*(Before we proceed, may I respectfully know your good name?)*`;
    }

    if (this.messages.length === 0) {
      this.messages.push({
        id: 'init-msg',
        sender: 'assistant',
        text: greetingText,
        timestamp: new Date(),
        intent: 'capability_query',
        supportPhone: this.supportPhone
      });
      this.pendingScrollToBottom = true;
    }
  }

  private updateGreetingForUser(name: string): void {
    if (!name) return;
    this.hasCapturedName = true;
    this.isAwaitingName = false;
    const initMsg = this.messages.find(m => m.id === 'init-msg' || m.id === 'init-fallback');
    if (initMsg) {
      initMsg.text = `नमस्ते **${name} जी**! 🙏\n\nWelcome to this **Full-Stack AI & LLM Engineering Portfolio Showcase**.\n\nℹ️ *For Learning Purpose Only: Dummy/sample entries in this portal are strictly for demonstrating knowledge and system architecture, not all live/complete official data.*\n\nDemonstrating LangGraph multi-agent orchestration, multi-cloud LLM routing, and PostgreSQL Vector RAG across Rajasthan's 10 divisions, 50 districts, tehsils, and pincodes. How may I assist you today?`;
    }
  }

  ngAfterViewChecked(): void {
    if (this.pendingScrollToBottom) {
      this.pendingScrollToBottom = false;
      this.scrollToBottom();
    }
    try {
      const el = this.quickChipsContainer?.nativeElement;
      if (el) {
        const key = `${el.scrollWidth}:${el.clientWidth}:${el.scrollLeft}`;
        if (key !== this.lastQuickScrollMetric) {
          this.lastQuickScrollMetric = key;
          Promise.resolve().then(() => this.updateQuickScrollButtons());
        }
      }
    } catch {}
  }

  loadCapabilities(): void {
    this.chatService.getCapabilities().subscribe({
      next: (data) => {
        this.capabilities = data;
        if (data.support_phone) {
          this.supportPhone = data.support_phone;
        }
        if (data.sample_prompts && data.sample_prompts.length > 0) {
          this.quickChips = data.sample_prompts;
        }
        this.setupInitialGreeting(data.greeting);
      },
      error: () => {
        this.setupInitialGreeting();
      }
    });
  }

  loadExampleQuestions(): void {
    this.chatService.getExampleQuestions().subscribe({
      next: (res) => {
        if (res && res.questions && res.questions.length > 0) {
          this.allQuestions = res.questions;
          if (res.categories && res.categories.length > 0) {
            this.questionCategories = res.categories;
          }
        }
      },
      error: () => {
        // Fallback array remains intact
      }
    });
  }

  // Modal Handlers
  openQuestionsModal(): void {
    this.isQuestionsModalOpen = true;
  }

  closeQuestionsModal(): void {
    this.isQuestionsModalOpen = false;
  }

  setCategory(category: string): void {
    this.selectedCategory = category;
  }

  get filteredQuestions(): ExampleQuestion[] {
    const term = this.questionSearchTerm.trim().toLowerCase();
    return this.allQuestions.filter(q => {
      const matchCat = this.selectedCategory === 'All' || q.category === this.selectedCategory;
      const matchSearch = !term ||
        q.question.toLowerCase().includes(term) ||
        q.tag.toLowerCase().includes(term) ||
        q.category.toLowerCase().includes(term);
      return matchCat && matchSearch;
    });
  }

  askQuestion(questionText: string): void {
    this.closeQuestionsModal();
    this.closeAboutModal();
    this.closeTextFlowModal();
    this.closeAudioFlowModal();
    this.inputQuery = questionText;
    this.sendMessage();
  }

  toggleSidebar(): void {
    this.isSidebarOpen = !this.isSidebarOpen;
  }

  toggleSteps(msg: ChatMessage): void {
    msg.stepsExpanded = !msg.stepsExpanded;
  }

  useChip(prompt: string): void {
    this.inputQuery = prompt;
    this.sendMessage();
  }

  sendMessage(): void {
    const q = this.inputQuery.trim();
    if (!q || this.isStreaming) return;

    // Reset inactivity privacy timer on user activity
    this.resetInactivityTimer();

    // Check if awaiting respectful user name (Req 9)
    if (this.isAwaitingName && !this.hasCapturedName) {
      const trimmed = q.trim();
      const nameMatch = trimmed.match(/(?:mera\s+naam|my\s+name\s+is|i\s+am|i'm|naam\s+hai|main\s+hoon|naam\s+h|naam)\s+([A-Za-z\u0900-\u097F\s]{2,30})/i);
      let detectedName = '';
      if (nameMatch && nameMatch[1]) {
        detectedName = nameMatch[1].replace(/(?:hai|hoon|ji|sir|madam)/gi, '').trim();
      } else if (trimmed.split(/\s+/).length <= 4 && !/^(what|where|how|tell|list|which|details|pincode|village|tehsil|district|division|kon|kaun|kahan|kya)/i.test(trimmed)) {
        detectedName = trimmed.replace(/^(i am|my name is|mera naam|naam|main)\s*/i, '').replace(/(?:hai|hoon|ji|sir|madam)/gi, '').trim();
      }

      if (detectedName && detectedName.length >= 2) {
        this.hasCapturedName = true;
        this.isAwaitingName = false;
        this.userService.setUserName(detectedName);

        // Append user message
        this.messages.push({
          id: 'usr-' + Date.now(),
          sender: 'user',
          text: q,
          timestamp: new Date()
        });
        this.inputQuery = '';

        // Respectful assistant response acknowledging name
        setTimeout(() => {
          this.messages.push({
            id: 'bot-name-ack-' + Date.now(),
            sender: 'assistant',
            text: `बहुत-बहुत धन्यवाद **${detectedName} जी**! 🙏\n\nआपसे जुड़कर अत्यंत प्रसन्नता हुई।\n\nयह प्रोजेक्ट modern AI, LLM, LangGraph, Python FastAPI और Full-Stack आर्किटेक्चर की क्षमताओं को प्रदर्शित करने के लिए बनाया गया एक पोर्टफोलियो शोकेस है।\n\nअब आप राजस्थान के किसी भी जिले, तहसील, उपखंड, गांव, नगरीय निकाय या पिनकोड के बारे में कोई भी प्रश्न पूछ सकते हैं!`,
            timestamp: new Date(),
            intent: 'capability_query',
            supportPhone: this.supportPhone
          });
        }, 300);
        return;
      } else {
        // User asked a question directly, proceed with normal answering
        this.isAwaitingName = false;
      }
    }

    // Append user message
    const userMsg: ChatMessage = {
      id: 'usr-' + Date.now(),
      sender: 'user',
      text: q,
      timestamp: new Date()
    };
    this.messages.push(userMsg);
    this.inputQuery = '';

    // Create assistant placeholder message
    const botMsgId = 'bot-' + Date.now();
    const botMsg: ChatMessage = {
      id: botMsgId,
      sender: 'assistant',
      text: '',
      timestamp: new Date(),
      isStreaming: true,
      viewMode: 'preview',
      pipelineSteps: [],
      stepsExpanded: false
    };
    this.messages.push(botMsg);
    this.isStreaming = true;
    this.userScrolledUp = false;
    this.pendingScrollToBottom = true;

    this.chatService.streamMessage(
      this.sessionId,
      q,
      (token: string) => {
        const msg = this.messages.find(m => m.id === botMsgId);
        if (msg) {
          msg.text += token.replace(/\*\*/g, '');
          if (!this.userScrolledUp) {
            this.pendingScrollToBottom = true;
          }
        }
      },
      (meta: any) => {
        const msg = this.messages.find(m => m.id === botMsgId);
        if (msg) {
          msg.isStreaming = false;
          msg.intent = meta.intent;
          msg.language = meta.language;
          msg.nextQuestions = meta.next_questions || [];
          msg.breadcrumbs = meta.breadcrumbs;
          msg.helplineCard = meta.helpline_card;
          msg.supportPhone = meta.support_phone || this.supportPhone;
          msg.mcpUsed = Boolean(meta.mcp_used);
          msg.mcpTool = meta.mcp_tool;
          msg.mcpTransport = meta.mcp_transport;
          msg.resolutionStage = meta.resolution_stage;
          msg.latencyMs = meta.latency_ms;
          if (Array.isArray(meta.pipeline_steps) && meta.pipeline_steps.length > 0) {
            msg.pipelineSteps = meta.pipeline_steps.map((s: any) => ({ ...s, status: 'done' }));
          } else if (msg.pipelineSteps) {
            msg.pipelineSteps = msg.pipelineSteps.map(s => ({ ...s, status: 'done' }));
          }
        }
        this.isStreaming = false;
        if (!this.userScrolledUp) {
          this.pendingScrollToBottom = true;
        }
      },
      (err: any) => {
        console.warn('Streaming error, falling back to standard POST /api/chat:', err);
        // Fallback to standard HTTP POST /api/chat if streaming is interrupted
        this.chatService.sendMessage(this.sessionId, q, this.selectedLanguage).subscribe({
          next: (res) => {
            const msg = this.messages.find(m => m.id === botMsgId);
            if (msg) {
              msg.isStreaming = false;
              msg.text = (res.response || '').replace(/\*\*/g, '');
              msg.intent = res.intent;
              msg.language = res.language;
              msg.nextQuestions = res.next_questions || [];
              msg.breadcrumbs = res.breadcrumbs;
              msg.helplineCard = res.helpline_card;
              msg.supportPhone = res.support_phone || this.supportPhone;
              msg.mcpUsed = Boolean(res.mcp_used);
              msg.mcpTool = res.mcp_tool;
              msg.mcpTransport = res.mcp_transport;
              msg.resolutionStage = res.resolution_stage;
              msg.latencyMs = res.latency_ms;
              if (Array.isArray(res.pipeline_steps)) {
                msg.pipelineSteps = res.pipeline_steps.map((s: any) => ({ ...s, status: 'done' }));
              }
            }
            this.isStreaming = false;
            if (!this.userScrolledUp) {
              this.pendingScrollToBottom = true;
            }
          },
          error: (fallbackErr) => {
            console.error('Chat fallback error:', fallbackErr);
            const msg = this.messages.find(m => m.id === botMsgId);
            if (msg) {
              msg.isStreaming = false;
              msg.text = `I encountered a connection issue while searching the knowledge graph. Please try again or call our helpline at ${this.supportPhone}.`;
              msg.helplineCard = true;
              msg.supportPhone = this.supportPhone;
            }
            this.isStreaming = false;
            if (!this.userScrolledUp) {
              this.pendingScrollToBottom = true;
            }
          }
        });
      },
      this.selectedLanguage,
      (step) => {
        const msg = this.messages.find(m => m.id === botMsgId);
        if (msg) {
          const steps = msg.pipelineSteps ? [...msg.pipelineSteps] : [];
          const idx = steps.findIndex(s => s.id === step.id);
          if (idx >= 0) {
            steps[idx] = step;
          } else {
            steps.push(step);
          }
          msg.pipelineSteps = steps;
        }
      }
    );
  }

  resetInactivityTimer(): void {
    if (!this.isChatHidden) {
      this.inactivitySecondsRemaining = 120;
    }
  }

  clearChat(): void {
    this.messages = [];
    this.sessionId = 'session-' + Math.random().toString(36).substring(2, 9);
    this.setupInitialGreeting();
  }

  isExportingChat: 'excel' | 'pdf' | null = null;

  exportChat(format: 'excel' | 'pdf'): void {
    if (this.isExportingChat || !this.messages.length) return;
    this.isExportingChat = format;
    const payload = {
      session_id: this.sessionId,
      language: this.selectedLanguage,
      support_phone: this.supportPhone,
      messages: this.messages.map((m) => ({
        id: m.id,
        sender: m.sender,
        text: m.text,
        timestamp: m.timestamp ? new Date(m.timestamp).toLocaleString() : '',
        intent: m.intent || '',
        breadcrumbs: m.breadcrumbs || [],
        resolutionStage: m.resolutionStage || ''
      }))
    };

    const obs = format === 'excel'
      ? this.chatService.exportChatExcel(payload)
      : this.chatService.exportChatPdf(payload);

    obs.subscribe({
      next: (blob) => {
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        const ext = format === 'excel' ? 'xlsx' : 'pdf';
        a.download = `rajmaster_chat_${this.sessionId}.${ext}`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);
        this.isExportingChat = null;
      },
      error: (err) => {
        this.isExportingChat = null;
        console.warn(`Chat ${format} export API failed, using instant client-side export:`, err);
        if (format === 'pdf') {
          this.exportChatClientPdf();
        } else {
          this.exportChatClientCsv();
        }
      }
    });
  }

  exportChatClientPdf(): void {
    const title = `RajMaster AI Chat Transcript - ${this.sessionId}`;
    const dateStr = new Date().toLocaleString();
    let html = `<!DOCTYPE html><html><head><meta charset="utf-8"><title>${title}</title>
      <style>
        body { font-family: system-ui, -apple-system, sans-serif; margin: 24px; color: #1e293b; background: #fff; }
        .header { background: #1e293b; color: white; padding: 18px 24px; border-radius: 12px; border-bottom: 4px solid #ea580c; }
        .header h1 { margin: 0; font-size: 20px; font-weight: 800; }
        .header p { margin: 6px 0 0; font-size: 12px; color: #fed7aa; }
        .meta { margin: 18px 0; padding: 12px 16px; background: #fff7ed; border: 1px solid #fdba74; border-radius: 8px; font-size: 12px; color: #9a3412; }
        .msg { margin-bottom: 16px; border: 1px solid #cbd5e1; border-radius: 10px; overflow: hidden; page-break-inside: avoid; }
        .msg-header { padding: 8px 14px; font-size: 11px; font-weight: bold; color: white; display: flex; justify-content: space-between; align-items: center; }
        .user-header { background: #ea580c; }
        .bot-header { background: #1e293b; }
        .msg-body { padding: 14px; font-size: 13px; line-height: 1.6; white-space: pre-wrap; background: white; word-break: break-word; }
        .user-body { background: #fffdf5; }
        .footer { margin-top: 32px; text-align: center; font-size: 11px; color: #64748b; border-top: 1px solid #e2e8f0; padding-top: 14px; }
        @media print {
          body { margin: 0; }
          .no-print { display: none; }
        }
      </style>
    </head><body>
      <div class="header">
        <h1>RajMaster AI — Full-Stack AI & LLM Systems Portfolio</h1>
        <p>Session ID: ${this.sessionId} • Exported: ${dateStr} • Helpline: ${this.supportPhone}</p>
      </div>
      <div class="meta">
        <strong>Conversation Summary:</strong> Total Messages: ${this.messages.length} • Language: ${this.selectedLanguage.toUpperCase()} • Lead AI Engineer: Rohit Jain (<a href="https://rohitjain-resume.vercel.app/" target="_blank">Portfolio & Resume</a>)
      </div>
    `;

    this.messages.forEach((m, idx) => {
      const isUser = m.sender === 'user';
      const senderTitle = isUser ? 'Citizen / User' : 'RajMaster AI Assistant';
      const headerClass = isUser ? 'user-header' : 'bot-header';
      const bodyClass = isUser ? 'user-body' : '';
      const time = m.timestamp ? new Date(m.timestamp).toLocaleTimeString() : '';
      const intentTag = m.intent ? ` [${m.intent.replace('_', ' ').toUpperCase()}]` : '';
      html += `
        <div class="msg">
          <div class="msg-header ${headerClass}">
            <span>#${idx + 1} ${senderTitle}${intentTag}</span>
            <span>${time}</span>
          </div>
          <div class="msg-body ${bodyClass}">${m.text || ''}</div>
        </div>
      `;
    });

    html += `
      <div class="footer">
        RajMaster AI Administrative & Geographic Support System • Engineered by Rohit Jain • <a href="https://rohitjain-resume.vercel.app/">https://rohitjain-resume.vercel.app/</a>
      </div>
      <script>
        window.onload = function() { window.print(); };
      </script>
    </body></html>`;

    const printWin = window.open('', '_blank');
    if (printWin) {
      printWin.document.open();
      printWin.document.write(html);
      printWin.document.close();
    } else {
      const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `rajmaster_chat_${this.sessionId}.html`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);
    }
  }

  exportChatClientCsv(): void {
    let csv = "Index,Sender,Time,Intent,Message\n";
    this.messages.forEach((m, idx) => {
      const sender = m.sender === 'user' ? 'Citizen' : 'RajMaster AI';
      const time = m.timestamp ? new Date(m.timestamp).toLocaleTimeString() : '';
      const intent = (m.intent || '').replace(/"/g, '""');
      const text = (m.text || '').replace(/"/g, '""').replace(/\n/g, ' ');
      csv += `${idx + 1},"${sender}","${time}","${intent}","${text}"\n`;
    });
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `rajmaster_chat_${this.sessionId}.csv`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.URL.revokeObjectURL(url);
  }

  onQuickChipsWheel(event: WheelEvent): void {
    try {
      const el = this.quickChipsContainer?.nativeElement;
      if (!el || el.scrollWidth <= el.clientWidth) return;
      if (Math.abs(event.deltaY) >= Math.abs(event.deltaX) && event.deltaY !== 0) {
        event.preventDefault();
        el.scrollLeft += event.deltaY;
        this.updateQuickScrollButtons();
      }
    } catch (err) {}
  }

  scrollQuickChips(direction: -1 | 1): void {
    try {
      const el = this.quickChipsContainer?.nativeElement;
      if (!el) return;
      el.scrollBy({ left: direction * 240, behavior: 'smooth' });
      setTimeout(() => this.updateQuickScrollButtons(), 250);
    } catch (err) {}
  }

  private lastQuickScrollMetric: string = '';

  updateQuickScrollButtons(): void {
    try {
      const el = this.quickChipsContainer?.nativeElement;
      if (!el) return;
      const canLeft = el.scrollLeft > 4;
      const canRight = el.scrollWidth - el.clientWidth - el.scrollLeft > 4;
      if (canLeft !== this.canScrollQuickLeft || canRight !== this.canScrollQuickRight) {
        this.canScrollQuickLeft = canLeft;
        this.canScrollQuickRight = canRight;
      }
    } catch (err) {}
  }

  onChatWheel(event: WheelEvent): void {
    if (event.deltaY < 0) {
      this.userScrolledUp = true;
      this.pendingScrollToBottom = false;
    }
  }

  onChatScroll(): void {
    try {
      const el = this.scrollContainer?.nativeElement;
      if (!el) return;
      const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
      this.userScrolledUp = distanceFromBottom > 24;
    } catch (err) {}
  }

  jumpToBottom(): void {
    this.userScrolledUp = false;
    this.pendingScrollToBottom = true;
    this.scrollToBottom();
  }

  private scrollToBottom(): void {
    try {
      if (this.scrollContainer) {
        this.scrollContainer.nativeElement.scrollTop = this.scrollContainer.nativeElement.scrollHeight;
      }
    } catch (err) {}
  }
}
