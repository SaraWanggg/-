// 初始化Socket.IO连接
const socket = io({
    reconnection: true,
    reconnectionAttempts: 5,
    reconnectionDelay: 1000
});

// DOM元素
const video = document.getElementById('video');
const canvas = document.getElementById('canvas');
const ctx = canvas.getContext('2d');
const gestureBtn = document.getElementById('gestureBtn');
const emotionBtn = document.getElementById('emotionBtn');
const voiceBtn = document.getElementById('voiceBtn');
const recordBtn = document.getElementById('recordBtn');
const feedback = document.getElementById('feedback');
const gestureStatus = document.getElementById('gestureStatus');
const emotionStatus = document.getElementById('emotionStatus');
const voiceStatus = document.getElementById('voiceStatus');
const recordingStatus = document.getElementById('recordingStatus');
const gestureStatusIndicator = document.getElementById('gestureStatusIndicator');
const emotionStatusIndicator = document.getElementById('emotionStatusIndicator');
const voiceStatusIndicator = document.getElementById('voiceStatusIndicator');

// 状态变量
let stream = null;
let mediaRecorder = null;
let audioChunks = [];
let isProcessing = {
    gesture: false,
    emotion: false,
    voice: false
};
let isConnected = false;
let videoReady = false;
let socketReady = false;

// 初始化视频
async function initVideo() {
    try {
        stream = await navigator.mediaDevices.getUserMedia({ video: true });
        video.srcObject = stream;
        
        await new Promise((resolve) => {
            video.onloadedmetadata = () => {
                canvas.width = video.videoWidth;
                canvas.height = video.videoHeight;
                videoReady = true;
                maybeStartFrameLoop();
                resolve();
            };
        });
    } catch (err) {
        console.error('Error accessing camera:', err);
        addFeedback('无法访问摄像头，请确保已授予权限。', 'error');
    }
}

// 初始化音频
async function initAudio() {
    try {
        const audioStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaRecorder = new MediaRecorder(audioStream);
        
        mediaRecorder.ondataavailable = (event) => {
            if (event.data.size > 0) {
                audioChunks.push(event.data);
            }
        };
        
        mediaRecorder.onstop = async () => {
            const audioBlob = new Blob(audioChunks, { type: 'audio/wav' });
            const reader = new FileReader();
            
            reader.onload = () => {
                socket.emit('process_audio', { audio: reader.result });
            };
            
            reader.readAsDataURL(audioBlob);
            audioChunks = [];
        };
    } catch (err) {
        console.error('Error accessing microphone:', err);
        addFeedback('无法访问麦克风，请确保已授予权限。', 'error');
    }
}

// 处理视频帧
function processFrame() {
    console.log('processFrame called', stream, isConnected);
    if (!stream || !isConnected) {
        console.log('stream或isConnected无效，跳过帧处理');
        return;
    }
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    const imageData = canvas.toDataURL('image/jpeg');
    if (isProcessing.gesture || isProcessing.emotion) {
        console.log('发送帧处理请求', isProcessing);
        socket.emit('process_frame', {
            frame: imageData,
            processGesture: isProcessing.gesture,
            processEmotion: isProcessing.emotion
        });
    }
    requestAnimationFrame(processFrame);
}

// 添加反馈消息
function addFeedback(message, type = 'info') {
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${type} p-2 mb-2 rounded-lg`;
    
    // 根据消息类型设置不同的样式
    switch(type) {
        case 'error':
            messageDiv.className += ' bg-red-100 text-red-700';
            break;
        case 'success':
            messageDiv.className += ' bg-green-100 text-green-700';
            break;
        case 'user':
            messageDiv.className += ' bg-blue-100 text-blue-700';
            break;
        case 'bot':
            messageDiv.className += ' bg-purple-100 text-purple-700';
            break;
        default:
            messageDiv.className += ' bg-gray-100 text-gray-700';
    }
    
    // 添加时间戳
    const timestamp = new Date().toLocaleTimeString();
    messageDiv.innerHTML = `<span class="text-xs text-gray-500">[${timestamp}]</span> ${message}`;
    
    // 添加到反馈区域
    feedback.appendChild(messageDiv);
    feedback.scrollTop = feedback.scrollHeight;
    
    // 打印到控制台以便调试
    console.log(`[${type}] ${message}`);
}

// 更新状态显示
function updateStatus(type, status) {
    const statusMap = {
        gesture: { element: gestureStatus, indicator: gestureStatusIndicator },
        emotion: { element: emotionStatus, indicator: emotionStatusIndicator },
        voice: { element: voiceStatus, indicator: voiceStatusIndicator }
    };
    
    const elements = statusMap[type];
    if (elements) {
        elements.element.textContent = status ? '运行中' : '已关闭';
        elements.indicator.textContent = status ? '运行中' : '未启动';
        elements.element.className = `text-sm ${status ? 'text-green-600' : 'text-gray-600'}`;
        elements.indicator.className = `text-sm ${status ? 'text-green-600' : 'text-gray-600'}`;
    }
}

// 开始录音
function startRecording() {
    if (mediaRecorder && mediaRecorder.state === 'inactive') {
        audioChunks = [];
        mediaRecorder.start();
        recordBtn.textContent = '停止录音';
        recordingStatus.textContent = '录音中...';
        recordBtn.classList.remove('bg-green-500', 'hover:bg-green-600');
        recordBtn.classList.add('bg-red-500', 'hover:bg-red-600');
    }
}

// 停止录音
function stopRecording() {
    if (mediaRecorder && mediaRecorder.state === 'recording') {
        mediaRecorder.stop();
        recordBtn.textContent = '开始录音';
        recordingStatus.textContent = '处理中...';
        recordBtn.classList.remove('bg-red-500', 'hover:bg-red-600');
        recordBtn.classList.add('bg-green-500', 'hover:bg-green-600');
    }
}

// 播放语音
function playAudio(audioData) {
    const audio = new Audio(audioData);
    audio.play();
}

// 切换功能状态
function toggleFeature(feature) {
    if (!isConnected) {
        addFeedback('未连接到服务器，请稍后重试', 'error');
        return;
    }
    
    isProcessing[feature] = !isProcessing[feature];
    updateStatus(feature, isProcessing[feature]);
    
    console.log(`切换${feature}功能:`, isProcessing[feature]);
    
    // 添加调试信息
    if (isProcessing[feature]) {
        console.log(`正在启动${feature}功能...`);
    } else {
        console.log(`正在关闭${feature}功能...`);
    }
    
    socket.emit('update_feature_status', {
        feature: feature,
        status: isProcessing[feature]
    });
    
    if (feature === 'voice') {
        recordBtn.disabled = !isProcessing[feature];
    }
}

// Socket.IO事件处理
socket.on('connect', () => {
    console.log('已连接到服务器');
    isConnected = true;
    socketReady = true;
    maybeStartFrameLoop();
    addFeedback('已连接到服务器', 'success');
    
    // 重新同步功能状态
    Object.keys(isProcessing).forEach(feature => {
        if (isProcessing[feature]) {
            console.log(`重新同步${feature}功能状态`);
            socket.emit('update_feature_status', {
                feature: feature,
                status: true
            });
        }
    });
});

socket.on('disconnect', () => {
    console.log('与服务器断开连接');
    isConnected = false;
    addFeedback('与服务器断开连接', 'error');
    
    // 重置所有功能状态
    Object.keys(isProcessing).forEach(feature => {
        isProcessing[feature] = false;
        updateStatus(feature, false);
    });
    
    // 禁用所有按钮
    gestureBtn.disabled = true;
    emotionBtn.disabled = true;
    voiceBtn.disabled = true;
    recordBtn.disabled = true;
});

socket.on('connect_error', (error) => {
    console.log('连接错误:', error);
    addFeedback('连接服务器失败，正在重试...', 'error');
});

socket.on('reconnect', (attemptNumber) => {
    console.log('重新连接成功，尝试次数:', attemptNumber);
    addFeedback('重新连接成功', 'info');
    isConnected = true;
    
    // 重新启用按钮
    gestureBtn.disabled = false;
    emotionBtn.disabled = false;
    voiceBtn.disabled = false;
    recordBtn.disabled = false;
    
    // 重新同步功能状态
    Object.keys(isProcessing).forEach(feature => {
        if (isProcessing[feature]) {
            socket.emit('update_feature_status', {
                feature: feature,
                status: true
            });
        }
    });
});

socket.on('gesture_detected', (data) => {
    console.log('收到手势识别结果:', data);
    addFeedback(`检测到手势: ${data.gesture}`, 'success');
});

socket.on('emotion_analyzed', (data) => {
    console.log('收到情感分析结果:', data);
    addFeedback(`情感分析结果: ${data.emotion}`, 'success');
});

socket.on('frame_processed', (data) => {
    console.log('收到处理后的帧');
    const img = new Image();
    img.onload = () => {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    };
    img.src = data.frame;
});

socket.on('error', (data) => {
    console.log('收到错误:', data);
    addFeedback(`错误: ${data.message}`, 'error');
});

socket.on('speech_recognized', (data) => {
    console.log('收到语音识别结果:', data);
    addFeedback(`语音识别: ${data.text}`, 'user');
    recordingStatus.textContent = '就绪';
});

socket.on('ai_response', (data) => {
    console.log('收到AI回复:', data);
    addFeedback(`小飞: ${data.text}`, 'bot');
});

socket.on('voice_response', (data) => {
    playAudio(data.audio);
});

socket.on('feature_status_updated', (data) => {
    console.log('功能状态更新:', data);
    if (data.success) {
        addFeedback(`${data.feature}功能已${data.status ? '开启' : '关闭'}`, 'success');
        // 更新本地状态
        isProcessing[data.feature] = data.status;
        updateStatus(data.feature, data.status);
    } else {
        addFeedback(`${data.feature}功能更新失败: ${data.error}`, 'error');
        // 恢复本地状态
        isProcessing[data.feature] = !data.status;
        updateStatus(data.feature, !data.status);
    }
});

// 按钮事件监听
gestureBtn.addEventListener('click', () => toggleFeature('gesture'));
emotionBtn.addEventListener('click', () => toggleFeature('emotion'));
voiceBtn.addEventListener('click', () => toggleFeature('voice'));
recordBtn.addEventListener('click', () => {
    if (mediaRecorder.state === 'recording') {
        stopRecording();
    } else {
        startRecording();
    }
});

// 新增辅助函数
function maybeStartFrameLoop() {
    if (videoReady && socketReady) {
        requestAnimationFrame(processFrame);
    }
}

// 初始化
initVideo();
initAudio(); 