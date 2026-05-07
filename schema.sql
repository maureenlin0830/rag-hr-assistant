-- RAG 系统数据库表结构

-- 创建 FAQ 问答表
CREATE TABLE IF NOT EXISTS faq (
    id INT PRIMARY KEY AUTO_INCREMENT,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    category VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 创建对话历史表
CREATE TABLE IF NOT EXISTS conversations (
    id INT PRIMARY KEY AUTO_INCREMENT,
    session_id VARCHAR(100) NOT NULL,
    user_message TEXT,
    assistant_message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_session_id (session_id)
);

-- 插入示例 FAQ 数据
INSERT INTO faq (question, answer, category) VALUES
('工资什么时候发？', '每月15日发放上月工资，遇节假日提前。', '薪酬'),
('年假有多少天？', '根据工龄：1-5年5天，5-10年10天，10年以上15天。', '假期'),
('怎么请假？', '通过OA系统提交请假申请，需提前3天。', '考勤');